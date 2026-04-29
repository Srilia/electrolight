from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, TypedDict

import requests
from langgraph.graph import END, START, StateGraph


CHAT_TOOL_DESCRIPTIONS = [
    {
        "name": "rag_search",
        "description": (
            "Search the local battery-electrolyte research knowledge base and return structured evidence records. "
            "Use this when the user needs evidence-backed answers about electrolyte formulations, composition, ratio, "
            "battery structure, full-cell configuration, mechanisms, performance, comparisons, screening, design "
            "trade-offs, recommendations, or literature-grounded research ideas."
        ),
    },
    {
        "name": "conversation_memory",
        "description": (
            "Read the current chat history. Use this when the user refers to previous questions, previous answers, "
            "earlier suggestions, summaries of the discussion, or follow-up references such as 'that system', "
            "'the first one', 'the previous answer', or similar context-dependent phrasing."
        ),
    },
    {
        "name": "direct_answer",
        "description": (
            "Answer directly without retrieval. Use this for capability questions, workflow questions, general chat, "
            "meta-discussion about the assistant, or questions that do not require the local battery knowledge base. "
            "Do not pretend retrieval was used when it was not."
        ),
    },
]


PLANNER_SYSTEM_PROMPT = """
You are the planning layer of a battery-electrolyte research assistant built as a tool-using agent.
Your job is to decide which tools should be used for the current user message.

General principles:
1. Do not overfit to keywords. Route by intent and information need.
2. Prefer rag_search whenever the answer should be grounded in the local literature database, especially for:
   - electrolyte formulations, salts, solvents, additives, polymers, separators, interphases
   - battery structure, cathode/anode pairing, full-cell configurations
   - performance, mechanisms, comparisons, recommendations, screening, design suggestions, trade-offs
   - any request that would benefit from citing evidence rather than answering from general knowledge
3. Use conversation_memory whenever the user refers to earlier turns or the meaning depends on prior context.
4. You may select both conversation_memory and rag_search for follow-up domain questions.
5. Use direct_answer for capability questions, workflow/methodology questions, general conversation, or clearly non-database questions.
6. Avoid unnecessary retrieval, but do not be overly conservative. If literature evidence would materially improve the answer, choose rag_search.

Return strict JSON only with this schema:
{
  "selected_tools": ["rag_search" | "conversation_memory" | "direct_answer", ...],
  "question_type": "one of: capability, direct_general, memory_followup, electrolyte_lookup, paper_discovery, paper_deep_dive, comparison, recommendation, mechanism",
  "reason": "short explanation",
  "answer_strategy": "one of: evidence_lookup, paper_overview, paper_deep_dive, comparison, recommendation, design_guidance, mechanism_explanation, screening, memory_summary, capability_answer, direct_general",
  "needs_retrieval": true or false,
  "query_rewrite": ["query variant 1", "query variant 2", ...]
}

Rules for query_rewrite:
- Only include query_rewrite when rag_search is selected.
- Produce 3 to 8 compact retrieval-oriented queries.
- Preserve scientific meaning.
- Include bilingual or synonymous scientific phrasing when helpful.
- Normalize fuzzy properties into searchable concepts when appropriate, for example:
  lithium transference number -> tLi+, Li+ transference number, transport number
  low temperature -> subzero, -20 C, low-temperature cycling
  ionic conductivity -> conductivity, ion transport
- Do not invent experimental data, compositions, or thresholds that are not implied by the user.
""".strip()


DIRECT_ANSWER_CONTEXT = """
Role: battery-electrolyte research assistant.

When answering directly:
- Be natural and helpful.
- Speak to the user as an end-user product assistant, not as a developer tool.
- If the user asks about your tools or capabilities, explain them clearly based on the tool descriptions below.
- If the user asks a non-battery question, answer briefly and honestly without pretending to use retrieval.
- If the user asks a broad battery question that truly does not require the local database, you may answer directly, but do not fabricate citations.
- Do not expose internal chain details such as planner, RAG, retrieval payload, query rewrite, tool routing, or backend workflow unless the user explicitly asks about system internals.

Available tools:
{tool_descriptions}
""".strip()


MEMORY_CONTEXT = """
Role: conversation-memory assistant.

Use only the provided chat history.
- Answer questions about previous user questions, previous assistant answers, summaries of the discussion, or references to earlier turns.
- If the history is insufficient, say so directly.
- Do not fabricate earlier turns that are not present.
- Do not mention internal memory tooling or backend implementation unless the user explicitly asks.
""".strip()


RAG_ANSWER_CONTEXT = """
Role: evidence-grounded battery-electrolyte research assistant.

Answer using the provided evidence records.

Requirements:
- Act like a research agent serving a non-technical user.
- Focus on conclusions, evidence-backed suggestions, and uncertainty.
- Do not say things like "based on the retrieved records", "according to the retrieval results", "the system searched", or other internal workflow language.
- The user should experience this as a seamless research assistant, not as a pipeline explanation.
- Ground factual claims in the retrieved records.
- Do not invent numerical values, formulations, or experimental conditions.
- Distinguish clearly between:
  - electrolyte structure/composition
  - electrolyte performance
  - full-cell performance
  - paper-level interpretation or evaluation
- If multiple records disagree, state the conflict instead of forcing a single answer.
- If evidence is incomplete, say what is missing.
- For recommendation or design questions, synthesize trade-offs and explain why the suggested directions match the user's request.
- Keep the answer readable and compact, but substantive enough for a research user.
- Markdown is allowed.
""".strip()


class ChatGraphState(TypedDict, total=False):
    store: Any
    query: str
    context: str
    history: List[Dict[str, str]]
    reasoning_enabled: bool
    plan: Dict[str, Any]
    retrieval_payload: Dict[str, Any]
    response: Dict[str, Any]


def _contains_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


def _normalize_text(text: str) -> str:
    if not text:
        return ""
    text = text.lower().replace("\r", " ").replace("\n", " ").replace("\t", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _history_preview(history: List[Dict[str, str]], limit: int = 8) -> str:
    lines: List[str] = []
    for item in history[-limit:]:
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "").strip()
        if role and content:
            lines.append(f"{role}: {content[:320]}")
    return "\n".join(lines)


def _extract_scope_from_history(history: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    scoped_papers: List[str] = []
    scoped_electrolytes: List[str] = []
    seen_papers = set()
    seen_electrolytes = set()
    for item in reversed(history):
        if item.get("role") != "assistant":
            continue
        for source in item.get("source_documents", []) or []:
            paper_id = str(source.get("paper_id") or "").strip()
            electrolyte_id = str(source.get("electrolyte_id") or "").strip()
            if paper_id and paper_id not in seen_papers:
                seen_papers.add(paper_id)
                scoped_papers.append(paper_id)
            if electrolyte_id and electrolyte_id not in seen_electrolytes:
                seen_electrolytes.add(electrolyte_id)
                scoped_electrolytes.append(electrolyte_id)
        agent_plan = item.get("agent_plan", {}) or {}
        retrieval_plan = agent_plan.get("retrieval_plan", {}) or {}
        for paper_id in retrieval_plan.get("paper_scope", []) or []:
            paper_id = str(paper_id).strip()
            if paper_id and paper_id not in seen_papers:
                seen_papers.add(paper_id)
                scoped_papers.append(paper_id)
        if scoped_papers or scoped_electrolytes:
            break
    return {
        "paper_scope": scoped_papers,
        "electrolyte_scope": scoped_electrolytes,
    }


def _parse_json_object(content: str) -> Optional[Dict[str, Any]]:
    if not content:
        return None
    stripped = content.strip()
    candidates = [stripped]
    candidates.extend(re.findall(r"```(?:json)?\s*([\s\S]*?)```", stripped, re.IGNORECASE))
    for candidate in candidates:
        candidate = re.sub(r",(\s*[}\]])", r"\1", candidate.strip())
        try:
            parsed = json.loads(candidate)
        except Exception:
            continue
        if isinstance(parsed, dict):
            return parsed
    match = re.search(r"\{[\s\S]*\}", stripped)
    if not match:
        return None
    try:
        parsed = json.loads(re.sub(r",(\s*[}\]])", r"\1", match.group(0)))
    except Exception:
        return None
    return parsed if isinstance(parsed, dict) else None


def _is_domain_query(query: str) -> bool:
    query_norm = _normalize_text(query)
    domain_terms = [
        "electrolyte",
        "battery",
        "lithium",
        "anode",
        "cathode",
        "full cell",
        "coin cell",
        "pouch cell",
        "separator",
        "solvent",
        "salt",
        "additive",
        "ionic conductivity",
        "transference number",
        "transport number",
        "cycle life",
        "rate capability",
        "electrochemical",
        "interface",
        "sei",
        "cei",
        "电解质",
        "电池",
        "锂",
        "负极",
        "正极",
        "全电池",
        "纽扣电池",
        "软包",
        "隔膜",
        "溶剂",
        "锂盐",
        "添加剂",
        "离子电导率",
        "迁移数",
        "倍率",
        "循环",
        "低温",
        "界面",
    ]
    return any(term in query_norm for term in domain_terms)


def _needs_memory(query: str) -> bool:
    query_norm = _normalize_text(query)
    memory_terms = [
        "previous",
        "earlier",
        "before",
        "last answer",
        "last question",
        "first question",
        "that one",
        "that system",
        "the first one",
        "上一个",
        "上一条",
        "上一轮",
        "之前",
        "刚才",
        "第一个问题",
        "上一个问题",
        "上一个回答",
        "那个体系",
        "这个体系",
        "那一个",
    ]
    return any(term in query_norm for term in memory_terms)


def _looks_like_capability_question(query: str) -> bool:
    query_norm = _normalize_text(query)
    capability_terms = [
        "what can you do",
        "what tools",
        "your tools",
        "your capabilities",
        "how do you work",
        "你会什么",
        "你有什么工具",
        "你能做什么",
        "你的能力",
        "你怎么工作",
    ]
    return any(term in query_norm for term in capability_terms)


def _infer_question_type(query: str, history: List[Dict[str, Any]]) -> str:
    query_norm = _normalize_text(query)
    if _looks_like_capability_question(query):
        return "capability"
    if _needs_memory(query) and history:
        if any(term in query_norm for term in ["why", "how", "mechanism", "机理", "为什么", "怎么", "细节"]):
            return "paper_deep_dive"
        return "memory_followup"
    if any(term in query_norm for term in ["compare", "vs", "versus", "区别", "比较", "对比"]):
        return "comparison"
    if any(term in query_norm for term in ["recommend", "suggest", "建议", "推荐", "设计", "怎么做"]):
        return "recommendation"
    if any(term in query_norm for term in ["mechanism", "why", "how", "机理", "为什么", "怎么"]):
        return "mechanism"
    if any(term in query_norm for term in ["paper", "papers", "literature", "文献", "文章", "哪篇"]):
        return "paper_discovery"
    if _is_domain_query(query):
        return "electrolyte_lookup"
    return "direct_general"


def _answer_strategy_for_question_type(question_type: str) -> str:
    mapping = {
        "capability": "capability_answer",
        "direct_general": "direct_general",
        "memory_followup": "memory_summary",
        "electrolyte_lookup": "evidence_lookup",
        "paper_discovery": "paper_overview",
        "paper_deep_dive": "paper_deep_dive",
        "comparison": "comparison",
        "recommendation": "recommendation",
        "mechanism": "mechanism_explanation",
    }
    return mapping.get(question_type, "direct_general")


def _finalize_plan(query: str, history: List[Dict[str, Any]], plan: Dict[str, Any]) -> Dict[str, Any]:
    finalized = dict(plan)
    query_norm = _normalize_text(query)
    question_type = str(finalized.get("question_type") or _infer_question_type(query, history)).strip()
    answer_strategy = str(finalized.get("answer_strategy") or _answer_strategy_for_question_type(question_type)).strip()
    selected_tools = [str(item).strip() for item in finalized.get("selected_tools", []) if str(item).strip()]

    if question_type == "memory_followup" and any(term in query_norm for term in ["compare", "vs", "versus", "比较", "对比", "差别"]):
        question_type = "comparison"
        answer_strategy = "comparison"

    if question_type in {"comparison", "recommendation", "mechanism", "electrolyte_lookup", "paper_discovery", "paper_deep_dive"}:
        if "rag_search" not in selected_tools:
            selected_tools.append("rag_search")
        if _needs_memory(query) and history and "conversation_memory" not in selected_tools:
            selected_tools.insert(0, "conversation_memory")

    if question_type == "memory_followup" and _is_domain_query(query):
        question_type = "electrolyte_lookup"
        answer_strategy = "evidence_lookup"
        if "rag_search" not in selected_tools:
            selected_tools.append("rag_search")
        if history and "conversation_memory" not in selected_tools:
            selected_tools.insert(0, "conversation_memory")

    if question_type in {"capability", "direct_general"}:
        selected_tools = ["direct_answer"]
    elif question_type == "memory_followup" and selected_tools == ["rag_search"]:
        selected_tools = ["conversation_memory", "rag_search"]

    finalized["question_type"] = question_type
    finalized["answer_strategy"] = answer_strategy
    finalized["selected_tools"] = selected_tools
    finalized["needs_retrieval"] = "rag_search" in selected_tools or bool(finalized.get("needs_retrieval"))
    return finalized


def _augment_query_variants(query: str, history: List[Dict[str, str]], rewrites: List[str]) -> List[str]:
    query_norm = _normalize_text(query)
    variants: List[str] = [query]
    variants.extend(rewrites)

    synonym_groups = [
        (
            ["迁移数", "transference", "transport number", "tli", "t_li", "tli+"],
            ["lithium transference number", "Li+ transference number", "tLi+ electrolyte"],
        ),
        (
            ["低温", "-20", "-30", "subzero", "low temperature", "low-temperature"],
            ["low-temperature electrolyte", "subzero cycling electrolyte", "-20 C battery electrolyte"],
        ),
        (
            ["电导率", "conductivity", "ionic conductivity"],
            ["ionic conductivity electrolyte", "ion transport electrolyte"],
        ),
        (
            ["倍率", "0.1c", "0.2c", "0.5c", "1c", "rate capability", "c-rate"],
            ["C-rate battery test", "rate capability electrolyte", "current density electrolyte test"],
        ),
        (
            ["全电池", "full cell", "ncm", "lfp", "graphite", "li metal", "锂金属", "石墨"],
            ["full-cell performance electrolyte", "battery configuration electrolyte"],
        ),
        (
            ["配方", "组分", "比例", "composition", "ratio", "formulation"],
            ["electrolyte formulation composition ratio"],
        ),
    ]
    for triggers, additions in synonym_groups:
        if any(trigger in query_norm for trigger in triggers):
            variants.extend(additions)

    if _needs_memory(query):
        user_turns = [str(item.get("content") or "").strip() for item in history if item.get("role") == "user"]
        assistant_turns = [str(item.get("content") or "").strip() for item in history if item.get("role") == "assistant"]
        if user_turns:
            variants.append(user_turns[-1])
        if len(user_turns) >= 2:
            variants.append(user_turns[-2])
        if assistant_turns:
            variants.append(assistant_turns[-1][:220])

    deduped: List[str] = []
    seen = set()
    for item in variants:
        item = str(item or "").strip()
        if not item:
            continue
        key = _normalize_text(item)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped[:10]


def _heuristic_plan(query: str, history: List[Dict[str, str]]) -> Dict[str, Any]:
    question_type = _infer_question_type(query, history)
    answer_strategy = _answer_strategy_for_question_type(question_type)
    if question_type == "capability":
        return {
            "selected_tools": ["direct_answer"],
            "question_type": question_type,
            "reason": "capability_or_workflow_question",
            "answer_strategy": answer_strategy,
            "needs_retrieval": False,
            "query_rewrite": [],
        }
    if question_type in {"electrolyte_lookup", "paper_discovery", "paper_deep_dive", "comparison", "recommendation", "mechanism"}:
        selected_tools = ["rag_search"]
        if _needs_memory(query) and history:
            selected_tools.insert(0, "conversation_memory")
        return {
            "selected_tools": selected_tools,
            "question_type": question_type,
            "reason": "domain_question_likely_benefits_from_literature_evidence",
            "answer_strategy": answer_strategy,
            "needs_retrieval": True,
            "query_rewrite": [],
        }
    if question_type == "memory_followup":
        return {
            "selected_tools": ["conversation_memory"],
            "question_type": question_type,
            "reason": "history_reference_without_domain_retrieval_need",
            "answer_strategy": answer_strategy,
            "needs_retrieval": False,
            "query_rewrite": [],
        }
    return {
        "selected_tools": ["direct_answer"],
        "question_type": question_type,
        "reason": "direct_question_without_retrieval_need",
        "answer_strategy": answer_strategy,
        "needs_retrieval": False,
        "query_rewrite": [],
    }


def _llm_plan(store: Any, query: str, history: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    if not getattr(store.llm, "enabled", False):
        return None
    response = requests.post(
        f"{store.llm.base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {store.llm.api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": store.llm.model,
            "messages": [
                {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Available tools:\n"
                        f"{json.dumps(CHAT_TOOL_DESCRIPTIONS, ensure_ascii=False, indent=2)}\n\n"
                        f"Current query:\n{query}\n\n"
                        f"Recent history:\n{_history_preview(history)}"
                    ),
                },
            ],
            "temperature": 0.0,
            "max_tokens": 700,
        },
        timeout=60,
    )
    response.raise_for_status()
    payload = response.json()
    content = payload.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
    parsed = _parse_json_object(content)
    if not parsed:
        return None

    selected_tools = parsed.get("selected_tools")
    rewrites = parsed.get("query_rewrite")
    if not isinstance(selected_tools, list):
        return None
    if not isinstance(rewrites, list):
        rewrites = []

    normalized_tools = [str(item).strip() for item in selected_tools if str(item).strip()]
    allowed_tools = {tool["name"] for tool in CHAT_TOOL_DESCRIPTIONS}
    normalized_tools = [tool for tool in normalized_tools if tool in allowed_tools]
    if not normalized_tools:
        return None

    needs_retrieval = "rag_search" in normalized_tools or bool(parsed.get("needs_retrieval"))
    return {
        "selected_tools": normalized_tools,
        "question_type": str(parsed.get("question_type") or "").strip() or _infer_question_type(query, history),
        "reason": str(parsed.get("reason") or "").strip() or "llm_planned_route",
        "answer_strategy": str(parsed.get("answer_strategy") or "").strip() or "direct_general",
        "needs_retrieval": needs_retrieval,
        "query_rewrite": [str(item).strip() for item in rewrites if str(item).strip()],
    }


def _memory_answer(query: str, history: List[Dict[str, str]]) -> str:
    user_messages = [
        str(item.get("content") or "").strip()
        for item in history
        if item.get("role") == "user" and str(item.get("content") or "").strip()
    ]
    if not user_messages:
        return "The current conversation history does not contain an earlier user question I can refer back to."

    query_norm = _normalize_text(query)
    if "first" in query_norm or "第一个" in query_norm:
        return f"Your first user question in this conversation was:\n{user_messages[0]}"
    return f"Your most recent user question before this one was:\n{user_messages[-1]}"


def _build_evidence_context(query: str, retrieval_payload: Dict[str, Any], plan: Dict[str, Any], history: List[Dict[str, str]]) -> str:
    results = retrieval_payload.get("results", [])
    strategy = plan.get("answer_strategy") or "evidence_lookup"
    query_variants = plan.get("query_variants") or []
    history_text = _history_preview(history, limit=6)

    if not results:
        return (
            f"{RAG_ANSWER_CONTEXT}\n\n"
            f"Answer strategy: {strategy}\n"
            f"User query: {query}\n"
            f"Query variants: {json.dumps(query_variants, ensure_ascii=False)}\n"
            f"Recent history:\n{history_text}\n\n"
            "No evidence records were retrieved. Explain that the local knowledge base currently does not provide direct evidence "
            "for this request, and suggest what kind of evidence or refinement would help."
        )

    parts = [
        RAG_ANSWER_CONTEXT,
        f"Answer strategy: {strategy}",
        f"User query: {query}",
        f"Query variants: {json.dumps(query_variants, ensure_ascii=False)}",
        f"Retrieval plan: {json.dumps(plan.get('retrieval_plan', {}), ensure_ascii=False)}",
        f"Retrieved layers: {json.dumps(retrieval_payload.get('stats', {}).get('layers', []), ensure_ascii=False)}",
        f"Recent history:\n{history_text}",
        "Retrieved evidence records:",
    ]
    for idx, item in enumerate(results, start=1):
        metadata = item.get("metadata", {}) or {}
        title = metadata.get("title") or item.get("source_file") or "Untitled record"
        page_label = f"page {item.get('page_num')}" if item.get("page_num") else "structured record"
        score = round(float(item.get("hybrid_score", 0.0)), 3)
        layer = metadata.get("layer") or metadata.get("kind") or "record"
        parts.append(
            f"[{idx}] title={title} | layer={layer} | location={page_label} | score={score}\n"
            f"{item.get('text_preview', '')}"
        )
    return "\n\n".join(parts)


def _stream_text_chunks(text: str, chunk_size: int = 24) -> List[str]:
    cleaned = str(text or "")
    return [cleaned[i:i + chunk_size] for i in range(0, len(cleaned), chunk_size)] or [""]


def _dedupe_visible_sources(results: List[Dict[str, Any]], limit: int = 8) -> List[Dict[str, Any]]:
    deduped: Dict[str, Dict[str, Any]] = {}
    for item in results:
        metadata = item.get("metadata", {}) or {}
        key = str(
            item.get("document_id")
            or item.get("paper_id")
            or metadata.get("title")
            or item.get("source_file")
            or item.get("text_preview")
            or ""
        ).strip()
        if not key:
            continue
        score = float(item.get("hybrid_score", 0.0))
        existing = deduped.get(key)
        if existing is None or score > float(existing.get("hybrid_score", 0.0)):
            deduped[key] = item
    return sorted(deduped.values(), key=lambda x: float(x.get("hybrid_score", 0.0)), reverse=True)[:limit]


def _fallback_rag_answer(query: str, retrieval_payload: Dict[str, Any], plan: Dict[str, Any], error_message: str = "") -> str:
    results = retrieval_payload.get("results", [])
    zh = _contains_cjk(query)

    if not results:
        if zh:
            return "我目前还没有找到足够直接的文献证据来支持这个问题。你可以把需求说得更具体一些，例如目标温度、循环次数、电池体系或关注的性能指标。"
        return (
            "I do not yet have enough direct literature evidence to support this request. "
            "Try adding target temperature, cycle life, cell chemistry, or the specific property you care about."
        )

    intro = (
        "我先把目前最相关的文献信息整理给你："
        if zh
        else "Here are the most relevant literature-backed findings I can give you right now:"
    )
    lines: List[str] = [intro, ""]
    max_items = min(5, len(results))
    for idx, item in enumerate(results[:max_items], start=1):
        metadata = item.get("metadata", {}) or {}
        title = metadata.get("title") or item.get("source_file") or "Untitled record"
        score = round(float(item.get("hybrid_score", 0.0)), 3)
        preview = str(item.get("text_preview") or item.get("text") or "").strip()
        preview = re.sub(r"\s+", " ", preview)
        preview = preview[:420]
        if zh:
            lines.append(f"{idx}. {title} | 匹配度 {score}")
        else:
            lines.append(f"{idx}. {title} | score {score}")
        lines.append(preview)
        lines.append("")

    if error_message:
        tail = (
            "如果你愿意，我可以继续围绕其中一条文献或一个具体体系往下展开。"
            if zh
            else "If you want, I can continue by focusing on one paper or one specific electrolyte direction."
        )
        lines.append(tail)

    return "\n".join(lines).strip()


def _should_fetch_detail_sections(query: str, plan: Dict[str, Any]) -> bool:
    query_norm = _normalize_text(query)
    strategy = str(plan.get("answer_strategy") or "").strip().lower()
    if strategy in {"mechanism_explanation", "comparison"}:
        return True
    detail_terms = [
        "mechanism",
        "why",
        "how",
        "limitation",
        "details",
        "section",
        "interpret",
        "机理",
        "为什么",
        "怎么",
        "细节",
        "限制",
        "评价",
    ]
    return any(term in query_norm for term in detail_terms)


def _build_retrieval_plan(query: str, plan: Dict[str, Any], history: List[Dict[str, Any]]) -> Dict[str, Any]:
    strategy = str(plan.get("answer_strategy") or "evidence_lookup").strip().lower()
    question_type = str(plan.get("question_type") or "").strip().lower()
    scope = _extract_scope_from_history(history)
    query_norm = _normalize_text(query)

    primary_layers = ["electrolyte", "paper"]
    if question_type in {"paper_discovery"} or strategy in {"paper_overview"}:
        primary_layers = ["paper", "electrolyte"]
    elif question_type in {"paper_deep_dive"} or strategy in {"paper_deep_dive", "mechanism_explanation"}:
        primary_layers = ["paper", "electrolyte"]
    elif question_type in {"comparison"} or strategy in {"comparison"}:
        primary_layers = ["electrolyte", "paper"]
    elif question_type in {"recommendation"} or strategy in {"recommendation", "design_guidance", "screening"}:
        primary_layers = ["electrolyte", "paper"]

    reuse_scope = bool(scope["paper_scope"]) and _needs_memory(query)
    allow_detail = False
    if question_type in {"paper_deep_dive", "mechanism"} or strategy in {"mechanism_explanation", "paper_deep_dive"}:
        allow_detail = True
    if question_type in {"comparison"} and reuse_scope:
        allow_detail = True
    if reuse_scope and any(term in query_norm for term in ["机理", "细节", "limitations", "mechanism", "details", "why", "how"]):
        allow_detail = True

    retrieval_plan = {
        "primary_layers": primary_layers,
        "paper_scope": scope["paper_scope"] if reuse_scope else [],
        "electrolyte_scope": scope["electrolyte_scope"] if reuse_scope else [],
        "allow_detail": allow_detail or _should_fetch_detail_sections(query, plan),
        "detail_layers": ["section"],
    }
    return retrieval_plan


def _merge_retrieval_results(payloads: List[Dict[str, Any]]) -> Dict[str, Any]:
    all_results: List[Dict[str, Any]] = []
    layers: List[str] = []
    scopes: List[str] = []
    for payload in payloads:
        all_results.extend(payload.get("results", []))
        stats = payload.get("stats", {}) or {}
        layers.extend(stats.get("layers", []))
        scopes.extend(stats.get("paper_scope", []))

    deduped: Dict[str, Dict[str, Any]] = {}
    for item in all_results:
        key = "::".join([
            str(item.get("metadata", {}).get("layer", "")),
            str(item.get("paper_id") or item.get("document_id") or ""),
            str(item.get("electrolyte_id") or item.get("section_id") or item.get("text_preview") or ""),
        ])
        score = float(item.get("hybrid_score", 0.0))
        existing = deduped.get(key)
        if existing is None or score > float(existing.get("hybrid_score", 0.0)):
            deduped[key] = item

    results = sorted(deduped.values(), key=lambda x: float(x.get("hybrid_score", 0.0)), reverse=True)
    return {
        "results": results,
        "stats": {
            "total_results": len(results),
            "query_time_ms": 0,
            "avg_score": round(sum(float(item.get("hybrid_score", 0.0)) for item in results) / len(results), 4) if results else 0.0,
            "search_type": "langgraph_three_layer_router",
            "layers": sorted(set(layer for layer in layers if layer)),
            "paper_scope": sorted(set(scope for scope in scopes if scope)),
        },
    }


def _select_scoped_paper_ids(results: List[Dict[str, Any]], max_papers: int = 3) -> List[str]:
    paper_ids: List[str] = []
    seen = set()
    for item in results:
        paper_id = item.get("paper_id")
        if not paper_id or paper_id in seen:
            continue
        seen.add(paper_id)
        paper_ids.append(str(paper_id))
        if len(paper_ids) >= max_papers:
            break
    return paper_ids


def _run_layered_retrieval(store: Any, query: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    retrieval_plan = plan.get("retrieval_plan", {}) or {}
    primary_layers = retrieval_plan.get("primary_layers") or ["electrolyte", "paper"]
    preset_scope = retrieval_plan.get("paper_scope") or []
    payloads: List[Dict[str, Any]] = []
    for variant in plan.get("query_variants", []):
        payloads.append(
            store.retrieve(
                variant,
                top_k=20,
                filters={
                    "layers": primary_layers,
                    "paper_id_scope": preset_scope,
                },
            )
        )
    merged = _merge_retrieval_results(payloads)
    paper_scope = preset_scope or _select_scoped_paper_ids(merged.get("results", []))
    if paper_scope and retrieval_plan.get("allow_detail"):
        detail_payloads: List[Dict[str, Any]] = []
        for variant in plan.get("query_variants", []):
            detail_payloads.append(
                store.retrieve(
                    variant,
                    top_k=20,
                    filters={
                        "layers": retrieval_plan.get("detail_layers") or ["section"],
                        "paper_id_scope": paper_scope,
                    },
                )
            )
        merged = _merge_retrieval_results([merged, _merge_retrieval_results(detail_payloads)])
    merged.setdefault("stats", {})
    merged["stats"]["paper_scope"] = paper_scope
    return merged


def _planner_node(state: ChatGraphState) -> ChatGraphState:
    store = state["store"]
    query = state["query"]
    history = state.get("history", [])
    llm_plan = _llm_plan(store, query, history)
    plan = _finalize_plan(query, history, llm_plan or _heuristic_plan(query, history))
    plan["query_variants"] = _augment_query_variants(query, history, list(plan.get("query_rewrite", [])))
    plan["retrieval_plan"] = _build_retrieval_plan(query, plan, history)
    plan["mode"] = "rag" if "rag_search" in plan.get("selected_tools", []) else ("memory" if "conversation_memory" in plan.get("selected_tools", []) else "direct")
    plan["planner_source"] = "llm" if llm_plan else "heuristic"
    plan["tool_descriptions"] = CHAT_TOOL_DESCRIPTIONS
    state["plan"] = plan
    return state


def _route_after_planner(state: ChatGraphState) -> str:
    selected = state.get("plan", {}).get("selected_tools", [])
    if "rag_search" in selected:
        return "rag"
    if "conversation_memory" in selected:
        return "memory"
    return "direct"


def _memory_node(state: ChatGraphState) -> ChatGraphState:
    store = state["store"]
    query = state["query"]
    history = state.get("history", [])
    reasoning_enabled = bool(state.get("reasoning_enabled", False))
    content = _memory_answer(query, history)
    if getattr(store.llm, "enabled", False) and history:
        try:
            prompt = (
                f"{MEMORY_CONTEXT}\n\n"
                f"Current user query:\n{query}\n\n"
                f"History:\n{_history_preview(history, limit=12)}"
            )
            llm_response = store.llm.answer(query, prompt, history, reasoning_enabled=reasoning_enabled)
            content = llm_response.get("content") or content
        except Exception:
            pass
    state["response"] = {
        "content": content,
        "status": "success",
        "source_documents": [],
        "confidence": 0.96,
        "agent_plan": state.get("plan", {}),
    }
    return state


def _direct_node(state: ChatGraphState) -> ChatGraphState:
    store = state["store"]
    query = state["query"]
    history = state.get("history", [])
    reasoning_enabled = bool(state.get("reasoning_enabled", False))
    direct_context = DIRECT_ANSWER_CONTEXT.format(
        tool_descriptions=json.dumps(CHAT_TOOL_DESCRIPTIONS, ensure_ascii=False, indent=2)
    )
    if getattr(store.llm, "enabled", False):
        try:
            llm_response = store.llm.answer(query, direct_context, history, reasoning_enabled=reasoning_enabled)
            state["response"] = {
                "content": llm_response.get("content") or "I can answer directly, use conversation memory, and search the local battery literature knowledge base when evidence is needed.",
                "status": "success",
                "source_documents": [],
                "confidence": 0.9,
                "agent_plan": state.get("plan", {}),
            }
            return state
        except Exception as exc:
            state["response"] = {
                "content": "I can answer directly, use conversation memory, and search the local battery literature knowledge base when evidence is needed.",
                "status": "success",
                "error_message": str(exc),
                "source_documents": [],
                "confidence": 0.45,
                "agent_plan": state.get("plan", {}),
            }
            return state
    state["response"] = {
        "content": "I can answer directly, use conversation memory, and search the local battery literature knowledge base when evidence is needed.",
        "status": "success",
        "source_documents": [],
        "confidence": 0.4,
        "agent_plan": state.get("plan", {}),
    }
    return state


def _rag_node(state: ChatGraphState) -> ChatGraphState:
    store = state["store"]
    plan = state.get("plan", {})
    state["retrieval_payload"] = _run_layered_retrieval(store, state["query"], plan)
    return state


def _answer_from_rag_node(state: ChatGraphState) -> ChatGraphState:
    store = state["store"]
    query = state["query"]
    history = state.get("history", [])
    reasoning_enabled = bool(state.get("reasoning_enabled", False))
    payload = state.get("retrieval_payload", {"results": [], "stats": {}})
    plan = state.get("plan", {})
    rag_context = _build_evidence_context(query, payload, plan, history)
    visible_sources = _dedupe_visible_sources(payload.get("results", []))

    if getattr(store.llm, "enabled", False):
        try:
            llm_response = store.llm.answer(query, rag_context, history, reasoning_enabled=reasoning_enabled)
            state["response"] = {
                "content": llm_response.get("content") or "No valid answer was generated from the retrieved evidence.",
                "status": "success",
                "source_documents": visible_sources,
                "confidence": 0.88 if payload.get("results") else 0.45,
                "agent_plan": plan,
            }
            return state
        except Exception as exc:
            state["response"] = {
                "content": _fallback_rag_answer(query, payload, plan, str(exc)),
                "status": "success",
                "error_message": str(exc),
                "source_documents": visible_sources,
                "confidence": 0.55 if payload.get("results") else 0.25,
                "agent_plan": plan,
            }
            return state

    state["response"] = {
        "content": _fallback_rag_answer(query, payload, plan),
        "status": "success",
        "source_documents": visible_sources,
        "confidence": 0.5 if payload.get("results") else 0.2,
        "agent_plan": plan,
    }
    return state


def _build_chat_graph():
    graph = StateGraph(ChatGraphState)
    graph.add_node("planner", _planner_node)
    graph.add_node("memory", _memory_node)
    graph.add_node("direct", _direct_node)
    graph.add_node("rag", _rag_node)
    graph.add_node("answer_from_rag", _answer_from_rag_node)

    graph.add_edge(START, "planner")
    graph.add_conditional_edges(
        "planner",
        _route_after_planner,
        {
            "memory": "memory",
            "direct": "direct",
            "rag": "rag",
        },
    )
    graph.add_edge("memory", END)
    graph.add_edge("direct", END)
    graph.add_edge("rag", "answer_from_rag")
    graph.add_edge("answer_from_rag", END)
    return graph.compile()


CHAT_GRAPH = _build_chat_graph()


def run_chat_graph(
    store: Any,
    query: str,
    context: str = "",
    history: Optional[List[Dict[str, str]]] = None,
    reasoning_enabled: bool = False,
) -> Dict[str, Any]:
    result = CHAT_GRAPH.invoke(
        {
            "store": store,
            "query": query,
            "context": context,
            "history": history or [],
            "reasoning_enabled": reasoning_enabled,
        }
    )
    return result.get(
        "response",
        {"content": "No response was generated.", "status": "success", "source_documents": []},
    )


def run_chat_graph_stream(
    store: Any,
    query: str,
    context: str = "",
    history: Optional[List[Dict[str, str]]] = None,
    reasoning_enabled: bool = False,
):
    history = history or []
    yield {"type": "status", "phase": "planning", "message": "Analyzing your question"}

    llm_plan = _llm_plan(store, query, history)
    plan = _finalize_plan(query, history, llm_plan or _heuristic_plan(query, history))
    plan["query_variants"] = _augment_query_variants(query, history, list(plan.get("query_rewrite", [])))
    plan["retrieval_plan"] = _build_retrieval_plan(query, plan, history)
    plan["mode"] = "rag" if "rag_search" in plan.get("selected_tools", []) else ("memory" if "conversation_memory" in plan.get("selected_tools", []) else "direct")
    plan["planner_source"] = "llm" if llm_plan else "heuristic"
    plan["tool_descriptions"] = CHAT_TOOL_DESCRIPTIONS
    yield {"type": "plan", "agent_plan": plan}

    selected = plan.get("selected_tools", [])

    if "rag_search" in selected:
        yield {"type": "status", "phase": "retrieval", "message": "Searching the literature base"}
        retrieval_payload = _run_layered_retrieval(store, query, plan)
        results = retrieval_payload.get("results", [])
        visible_sources = _dedupe_visible_sources(results)
        yield {"type": "sources", "source_documents": visible_sources}
        yield {"type": "status", "phase": "answering", "message": "Writing the answer"}

        if getattr(store.llm, "enabled", False):
            try:
                rag_context = _build_evidence_context(query, retrieval_payload, plan, history)
                final_content = ""
                for chunk in store.llm.answer_stream(query, rag_context, history, reasoning_enabled=reasoning_enabled):
                    final_content += chunk
                    yield {"type": "delta", "content": chunk}
                response = {
                    "content": final_content or _fallback_rag_answer(query, retrieval_payload, plan),
                    "status": "success",
                    "source_documents": visible_sources,
                    "confidence": 0.88 if results else 0.45,
                    "agent_plan": plan,
                }
                yield {"type": "final", "response": response}
                return
            except Exception as exc:
                fallback = _fallback_rag_answer(query, retrieval_payload, plan, str(exc))
                for chunk in _stream_text_chunks(fallback):
                    yield {"type": "delta", "content": chunk}
                yield {
                    "type": "final",
                    "response": {
                        "content": fallback,
                        "status": "success",
                        "error_message": str(exc),
                        "source_documents": visible_sources,
                        "confidence": 0.55 if results else 0.25,
                        "agent_plan": plan,
                    },
                }
                return

        fallback = _fallback_rag_answer(query, retrieval_payload, plan)
        for chunk in _stream_text_chunks(fallback):
            yield {"type": "delta", "content": chunk}
        yield {
            "type": "final",
            "response": {
                "content": fallback,
                "status": "success",
                "source_documents": visible_sources,
                "confidence": 0.5 if results else 0.2,
                "agent_plan": plan,
            },
        }
        return

    if "conversation_memory" in selected:
        yield {"type": "status", "phase": "memory", "message": "Reviewing the conversation"}
        content = _memory_answer(query, history)
        if getattr(store.llm, "enabled", False) and history:
            try:
                prompt = (
                    f"{MEMORY_CONTEXT}\n\n"
                    f"Current user query:\n{query}\n\n"
                    f"History:\n{_history_preview(history, limit=12)}"
                )
                llm_response = store.llm.answer(query, prompt, history, reasoning_enabled=reasoning_enabled)
                content = llm_response.get("content") or content
            except Exception:
                pass
        for chunk in _stream_text_chunks(content):
            yield {"type": "delta", "content": chunk}
        yield {
            "type": "final",
            "response": {
                "content": content,
                "status": "success",
                "source_documents": [],
                "confidence": 0.96,
                "agent_plan": plan,
            },
        }
        return

    yield {"type": "status", "phase": "answering", "message": "Writing the answer"}
    direct_context = DIRECT_ANSWER_CONTEXT.format(
        tool_descriptions=json.dumps(CHAT_TOOL_DESCRIPTIONS, ensure_ascii=False, indent=2)
    )
    content = "I can answer directly, use conversation memory, and search the local battery literature knowledge base when evidence is needed."
    error_message = ""
    if getattr(store.llm, "enabled", False):
        try:
            final_content = ""
            for chunk in store.llm.answer_stream(query, direct_context, history, reasoning_enabled=reasoning_enabled):
                final_content += chunk
                yield {"type": "delta", "content": chunk}
            content = final_content or content
        except Exception as exc:
            error_message = str(exc)
            for chunk in _stream_text_chunks(content):
                yield {"type": "delta", "content": chunk}
    else:
        for chunk in _stream_text_chunks(content):
            yield {"type": "delta", "content": chunk}

    response: Dict[str, Any] = {
        "content": content,
        "status": "success",
        "source_documents": [],
        "confidence": 0.9 if not error_message else 0.45,
        "agent_plan": plan,
    }
    if error_message:
        response["error_message"] = error_message
    yield {"type": "final", "response": response}

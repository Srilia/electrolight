from __future__ import annotations

import json
import math
import os
import re
import shutil
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import requests

from backend.pdf_processor import PDFProcessor


RUNTIME_DIR = Path("data/app_runtime")
UPLOADS_DIR = RUNTIME_DIR / "uploads"
PDF_PREVIEWS_DIR = RUNTIME_DIR / "pdf_previews"
DOCUMENTS_PATH = RUNTIME_DIR / "documents.json"
CHAT_HISTORY_PATH = RUNTIME_DIR / "chat_history.json"
SETTINGS_PATH = RUNTIME_DIR / "settings.json"

ANALYSIS_MODE_EXTERNAL = "external_ai"
DEEPSEEK_MODEL_SCALE_FLASH = "flash"
DEEPSEEK_MODEL_SCALE_PRO = "pro"
DEEPSEEK_DEFAULT_MODEL_SCALE = DEEPSEEK_MODEL_SCALE_FLASH
DEEPSEEK_MODEL_NAME_BY_SCALE = {
    DEEPSEEK_MODEL_SCALE_FLASH: "deepseek-v4-flash",
    DEEPSEEK_MODEL_SCALE_PRO: "deepseek-v4-pro",
}

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "under", "using",
    "used", "use", "are", "was", "were", "been", "can", "may", "than", "their",
    "have", "has", "had", "into", "also", "such", "these", "those", "between",
    "through", "based", "current", "review", "paper", "study", "journal", "page",
    "research", "literature", "material", "materials", "battery", "electrolyte",
    "result", "results", "information", "relevant", "current",
}

NOISE_PATTERNS = [
    re.compile(r"https?://", re.IGNORECASE),
    re.compile(r"\bdoi\b", re.IGNORECASE),
    re.compile(r"\bpage\s+\d+", re.IGNORECASE),
    re.compile(r"\breceived:\b", re.IGNORECASE),
    re.compile(r"\baccepted:\b", re.IGNORECASE),
    re.compile(r"\be-issn\b", re.IGNORECASE),
]

class ExternalAIAnalysisError(RuntimeError):
    pass


def _load_dotenv() -> None:
    env_path = Path(".env")
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _normalize_text(text: str) -> str:
    if not text:
        return ""
    replacements = {
        "\u2103": " c ",
        "\u00b0c": " c ",
        "℃": " c ",
        "°c": " c ",
        "\u2013": "-",
        "\u2014": "-",
        "\u2212": "-",
        "\u00d7": "x",
        "\u3000": " ",
    }
    normalized = text.lower()
    for source, target in replacements.items():
        normalized = normalized.replace(source, target)
    normalized = re.sub(r"[\r\n\t]+", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip()


def _contains_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def _tokenize(text: str) -> List[str]:
    normalized = _normalize_text(text)
    latin_tokens = re.findall(r"[a-z0-9][a-z0-9\-\./+%]*", normalized)
    latin_tokens = [t for t in latin_tokens if len(t) > 1 and t not in STOPWORDS]
    cjk_chars = re.findall(r"[\u4e00-\u9fff]", normalized)
    cjk_tokens = []
    if cjk_chars:
        cjk_tokens.extend(cjk_chars)
        cjk_tokens.extend(
            "".join(cjk_chars[i:i + 2]) for i in range(len(cjk_chars) - 1)
        )
    return latin_tokens + cjk_tokens


def _is_noise_line(text: str) -> bool:
    compact = _normalize_text(text)
    if len(compact) < 20:
        return True
    return any(pattern.search(compact) for pattern in NOISE_PATTERNS)


def _split_sentences(text: str) -> List[str]:
    text = text.replace("\r", "\n")
    parts = re.split(r"(?<=[銆傦紒锛??\.])\s+|\n{2,}", text)
    return [part.strip() for part in parts if part.strip()]


def _dedupe(items: Iterable[str]) -> List[str]:
    seen = set()
    result = []
    for item in items:
        if not item or item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def _safe_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _cosine_like_score(query_terms: List[str], target_terms: List[str]) -> float:
    if not query_terms or not target_terms:
        return 0.0
    query_counter = Counter(query_terms)
    target_counter = Counter(target_terms)
    overlap = sum(min(query_counter[t], target_counter[t]) for t in query_counter if t in target_counter)
    if overlap == 0:
        return 0.0
    return overlap / math.sqrt(len(query_terms) * len(target_terms))


def _keyword_bonus(query_norm: str, text_norm: str) -> float:
    bonus = 0.0
    for term in re.findall(r"[a-z0-9\-]+", query_norm):
        if len(term) > 2 and term in text_norm:
            bonus += 0.08
    for term in re.findall(r"[\u4e00-\u9fff]{2,}", query_norm):
        if term in text_norm:
            bonus += 0.12
    if re.search(r"-\s*20|浣庢俯|subzero|low temperature", query_norm):
        if re.search(r"-\s*20|-20|浣庢俯|subzero|low temperature", text_norm):
            bonus += 0.25
    return bonus


def _format_metric(metric: Dict[str, Any]) -> Optional[str]:
    metric_type = metric.get("metric_type")
    value = metric.get("value")
    unit = metric.get("unit", "")
    condition = metric.get("condition") or ""
    cycle_number = metric.get("cycle_number")
    voltage_range = metric.get("voltage_range")
    if value is None or not metric_type:
        return None
    pieces = [f"{metric_type}: {value}{unit}".strip()]
    if condition:
        pieces.append(condition)
    if cycle_number:
        pieces.append(f"{cycle_number} cycles")
    if voltage_range:
        pieces.append(f"window {voltage_range}")
    return ", ".join(pieces)


def _extract_doi(text: str) -> str:
    if not text:
        return ""
    match = re.search(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+\b", text, re.IGNORECASE)
    if not match:
        return ""
    return match.group(0).rstrip(".,;) ]")


def _build_provider_http_error(provider_name: str, response: requests.Response) -> str:
    detail = ""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            detail = str(payload.get("error") or payload.get("message") or payload.get("detail") or "").strip()
    except ValueError:
        detail = response.text.strip()
    detail = detail[:400] if detail else ""
    if detail:
        return f"{provider_name} request failed ({response.status_code}): {detail}"
    return f"{provider_name} request failed with status {response.status_code}"


class DeepSeekResponder:
    def __init__(self) -> None:
        _load_dotenv()
        self.api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
        self._env_model = os.getenv("DEEPSEEK_MODEL", DEEPSEEK_MODEL_NAME_BY_SCALE[DEEPSEEK_DEFAULT_MODEL_SCALE]).strip()
        self.model_scale = self._coerce_model_scale(self._env_model)
        self.base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip().rstrip("/")

    def set_api_key(self, api_key: str) -> None:
        self.api_key = str(api_key or "").strip()

    @staticmethod
    def _coerce_model_scale(value: Any) -> str:
        normalized = str(value or "").strip().lower()
        if normalized in {DEEPSEEK_MODEL_SCALE_PRO, DEEPSEEK_MODEL_NAME_BY_SCALE[DEEPSEEK_MODEL_SCALE_PRO]}:
            return DEEPSEEK_MODEL_SCALE_PRO
        if normalized in {
            "deepseek-chat",
            "deepseek-reasoner",
            DEEPSEEK_MODEL_SCALE_FLASH,
            DEEPSEEK_MODEL_NAME_BY_SCALE[DEEPSEEK_MODEL_SCALE_FLASH],
        }:
            return DEEPSEEK_MODEL_SCALE_FLASH
        return DEEPSEEK_DEFAULT_MODEL_SCALE

    def set_model_scale(self, model_scale: str) -> None:
        self.model_scale = self._coerce_model_scale(model_scale)

    @property
    def model(self) -> str:
        return DEEPSEEK_MODEL_NAME_BY_SCALE.get(
            self._coerce_model_scale(self.model_scale),
            DEEPSEEK_MODEL_NAME_BY_SCALE[DEEPSEEK_DEFAULT_MODEL_SCALE],
        )

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.api_key != "your_api_key_here")

    def answer(
        self,
        query: str,
        context: str,
        history: List[Dict[str, str]],
        reasoning_enabled: bool = False,
    ) -> Dict[str, Any]:
        if not self.enabled:
            return {
                "content": "",
                "status": "error",
                "error_message": "DEEPSEEK_API_KEY not configured",
            }
        messages = [{
            "role": "system",
            "content": (
                "You are a battery-electrolyte research assistant. "
                "Answer from the provided evidence when possible. "
                "State electrolyte structure, composition, test conditions, performance, and limitations clearly. "
                "If evidence is incomplete, say so explicitly. "
                "Respond in Chinese when the user asks in Chinese."
            ),
        }]
        for item in history[-6:]:
            role = item.get("role")
            content = item.get("content")
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": content})
        messages.append({
            "role": "user",
            "content": f"Question:\n{query}\n\nAvailable evidence:\n{context}",
        })
        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 1200,
                "thinking": {
                    "type": "enabled" if reasoning_enabled else "disabled",
                },
            },
            timeout=90,
        )
        response.raise_for_status()
        payload = response.json()
        content = payload.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        usage = payload.get("usage", {})
        return {
            "content": content,
            "status": "success",
            "tokens_used": usage.get("total_tokens"),
        }

    def answer_stream(
        self,
        query: str,
        context: str,
        history: List[Dict[str, str]],
        reasoning_enabled: bool = False,
    ) -> Iterable[str]:
        if not self.enabled:
            return

        messages = [{
            "role": "system",
            "content": (
                "You are a battery-electrolyte research assistant. "
                "Answer from the provided evidence when possible. "
                "State electrolyte structure, composition, test conditions, performance, and limitations clearly. "
                "If evidence is incomplete, say so explicitly. "
                "Respond in Chinese when the user asks in Chinese."
            ),
        }]
        for item in history[-6:]:
            role = item.get("role")
            content = item.get("content")
            if role in {"user", "assistant"} and content:
                messages.append({"role": role, "content": content})
        messages.append({
            "role": "user",
            "content": f"Question:\n{query}\n\nAvailable evidence:\n{context}",
        })

        with requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 1200,
                "stream": True,
                "thinking": {
                    "type": "enabled" if reasoning_enabled else "disabled",
                },
            },
            timeout=120,
            stream=True,
        ) as response:
            response.raise_for_status()
            for raw_line in response.iter_lines(decode_unicode=True):
                if not raw_line:
                    continue
                line = raw_line.strip()
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    break
                try:
                    data = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                choices = data.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                content = delta.get("content")
                if content:
                    yield str(content)

    def extract_electrolyte(self, candidate_text: str) -> Dict[str, Any]:
        if not self.enabled:
            return {"status": "error", "error_message": "DEEPSEEK_API_KEY not configured"}
        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Extract the explicit electrolyte composition from the snippets. "
                            "Return JSON only with keys electrolyte_system, lithium_salt, solvents, additives, evidence. "
                            "If uncertain, keep fields empty."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "Snippets:\n"
                            f"{candidate_text}\n\n"
                            "Return strict JSON only."
                        ),
                    },
                ],
                "temperature": 0.0,
                "max_tokens": 300,
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        return {
            "status": "success",
            "content": payload.get("choices", [{}])[0].get("message", {}).get("content", "").strip(),
            "tokens_used": payload.get("usage", {}).get("total_tokens"),
        }

    def summarize_formulations(self, candidate_text: str) -> Dict[str, Any]:
        if not self.enabled:
            raise ExternalAIAnalysisError("DeepSeek API key is not configured")
        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are deduplicating electrolyte formulations mentioned in one battery paper. "
                            "Given candidate snippets from the full paper, merge repeated mentions and return at most 3 distinct formulations. "
                            "Return strict JSON with keys: summary, formulations. "
                            "Each formulation must contain: electrolyte_system, lithium_salt, solvents, additives, evidence. "
                            "Keep values short, do not invent missing chemicals, and prefer explicit compositions."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "Candidate snippets from the paper:\n"
                            f"{candidate_text}\n\n"
                            "Return compact JSON only."
                        ),
                    },
                ],
                "temperature": 0.0,
                "max_tokens": 500,
            },
            timeout=30,
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise ExternalAIAnalysisError(_build_provider_http_error("DeepSeek", response)) from exc
        payload = response.json()
        return {
            "status": "success",
            "content": payload.get("choices", [{}])[0].get("message", {}).get("content", "").strip(),
            "tokens_used": payload.get("usage", {}).get("total_tokens"),
        }

    def analyze_paper(self, paper_text: str, title: str = "", doi: str = "") -> Dict[str, Any]:
        if not self.enabled:
            raise ExternalAIAnalysisError("DeepSeek API key is not configured")
        digest_response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are reading the cleaned full text of a single public battery paper. "
                            "First build a precise paper digest before any structured extraction. "
                            "Focus only on electrolyte systems actually studied or experimentally validated in this paper. "
                            "Match every metric, structure, and conclusion to the correct electrolyte system. "
                            "Do not mix data from different electrolyte systems. "
                            "If the paper mentions the same electrolyte in multiple sections, merge those mentions into one electrolyte block. "
                            "If a metric is uncertain or conflicting, do not output both values as if they were equally valid; keep the best-supported one and mention uncertainty briefly. "
                            "For lithium-ion transference number or transport number, there should normally be only one value per electrolyte unless clearly measured under different explicit conditions."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "Read this cleaned full text and produce a compact paper digest in plain text.\n"
                            "Use this exact section structure:\n"
                            "Paper Summary:\n"
                            "Research Objective:\n"
                            "Paper Evaluation:\n"
                            "Natural Section Notes:\n"
                            "- Section or subsection heading in paper order\n"
                            "- What this section studies\n"
                            "- Relevant electrolyte or cell system\n"
                            "- Key result, evidence, or conclusion\n"
                            "Electrolyte Blocks:\n"
                            "- Name / role / electrolyte type\n"
                            "- Exact composition, salts, solvents, additives, ratios\n"
                            "- Matched battery structure only for this electrolyte\n"
                            "- Matched electrolyte-level performance only for this electrolyte\n"
                            "- Matched full-cell performance only for this electrolyte\n"
                            "- High-value details\n"
                            "- Best supporting evidence and page clues\n"
                            "- Uncertainty notes\n\n"
                            "Rules:\n"
                            "- Only include experimentally studied electrolyte systems.\n"
                            "- Merge repeated mentions of the same electrolyte into one block.\n"
                            "- Keep exact chemistry and ratios when available.\n"
                            "- Keep metrics attached to the correct electrolyte block.\n"
                            "- Do not output JSON in this step.\n\n"
                            f"Title: {title}\n"
                            f"DOI: {doi}\n\n"
                            "Cleaned full text:\n"
                            f"{paper_text}"
                        ),
                    },
                ],
                "temperature": 0.0,
                "max_tokens": 2200,
            },
            timeout=180,
        )
        try:
            digest_response.raise_for_status()
        except requests.HTTPError as exc:
            raise ExternalAIAnalysisError(_build_provider_http_error("DeepSeek", digest_response)) from exc
        digest_payload = digest_response.json()
        paper_digest = digest_payload.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        if not paper_digest:
            raise ExternalAIAnalysisError("DeepSeek paper digest step returned empty content")

        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are extracting structured battery-paper data for a local research database. "
                            "The input is a paper digest generated from the cleaned full text of a single public paper. "
                            "Focus only on electrolyte systems that this paper actually studies or experimentally validates. "
                            "Return strict JSON only. Your output must contain one paper_card, multiple electrolyte_records, and multiple semantic paper_sections. "
                            "Keep one electrolyte record per distinct electrolyte type or formulation family discussed as a real experimental object in the paper. "
                            "You must correctly distinguish how many main electrolyte systems are truly studied in this paper, then attach the matching battery structure and performance only to the corresponding electrolyte record. "
                            "Do not merge different electrolyte systems into one record, and do not split one electrolyte system into multiple redundant records because it appears in multiple sections. "
                            "Do not include background literature examples or generic review statements unless the paper explicitly evaluates them. "
                            "If one electrolyte record contains conflicting versions of the same metric, keep only the best-supported value unless the digest clearly states the measurements were made under different explicit conditions. "
                            "paper_sections must follow the paper's natural section or subsection order rather than a fixed semantic bucket template. "
                            "Prefer explicit section or subsection headings from the paper, such as 1, 1.1, 1.2, 2, 2.1, Results, Discussion, or Conclusion. "
                            "Each section_summary must be a dense research note rather than a generic overview. "
                            "For each section_summary, capture the concrete research object or design strategy, the relevant electrolyte or cell system, the key experimental result or evidence, and the authors' conclusion or implication whenever those elements are available. "
                            "Do not write vague statements such as 'this section discusses' or 'the authors report' without concrete chemistry, structure, conditions, metrics, or conclusions. "
                            "If the digest provides numbers, materials, temperatures, rates, cell types, or mechanisms for that section, keep them attached to the correct section_summary. "
                            "If a section is mainly contextual and contains no concrete result, keep the summary short and explicitly state its role, such as research motivation or limitation. "
                            "Do not collapse the paper into generic sections titled Electrolyte Formulations, Performance Summary, or Paper Summary unless those are explicit headings in the paper."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "Analyze this battery paper and return strict JSON with this schema:\n"
                            "{"
                            "\"paper_card\": {"
                            "\"paper_type\": string,"
                            "\"research_objective\": string,"
                            "\"short_summary\": string,"
                            "\"detailed_summary\": string,"
                            "\"paper_evaluation\": string,"
                            "\"topic_keywords\": string[],"
                            "\"materials_keywords\": string[],"
                            "\"keywords\": string[]"
                            "},"
                            "\"electrolyte_records\": [{"
                            "\"name\": string,"
                            "\"electrolyte_type\": string,"
                            "\"electrolyte_system\": string,"
                            "\"lithium_salt\": string[],"
                            "\"solvents\": string[],"
                            "\"additives\": string[],"
                            "\"ratios\": string[],"
                            "\"battery_structure\": {"
                            "\"cell_type\": string,"
                            "\"cathode\": string,"
                            "\"anode\": string,"
                            "\"separator\": string,"
                            "\"electrolyte\": string,"
                            "\"configuration\": string"
                            "},"
                            "\"electrolyte_performance\": [{"
                            "\"metric_type\": string,"
                            "\"value\": number,"
                            "\"unit\": string,"
                            "\"condition\": string,"
                            "\"temperature\": number,"
                            "\"cycle_number\": number,"
                            "\"current_density\": string,"
                            "\"page_num\": number"
                            "}],"
                            "\"full_cell_performance\": [{"
                            "\"metric_type\": string,"
                            "\"value\": number,"
                            "\"unit\": string,"
                            "\"condition\": string,"
                            "\"temperature\": number,"
                            "\"cycle_number\": number,"
                            "\"current_density\": string,"
                            "\"page_num\": number"
                            "}],"
                            "\"cell_records\": [{"
                            "\"label\": string,"
                            "\"battery_structure\": {"
                            "\"cell_type\": string,"
                            "\"cathode\": string,"
                            "\"anode\": string,"
                            "\"separator\": string,"
                            "\"electrolyte\": string,"
                            "\"configuration\": string"
                            "},"
                            "\"full_cell_performance\": [{"
                            "\"metric_type\": string,"
                            "\"value\": number,"
                            "\"unit\": string,"
                            "\"condition\": string,"
                            "\"temperature\": number,"
                            "\"cycle_number\": number,"
                            "\"current_density\": string,"
                            "\"page_num\": number"
                            "}]"
                            "}],"
                            "\"additional_details\": [string],"
                            "\"evaluation\": string,"
                            "\"electrolyte_summary\": string,"
                            "\"page_num\": number,"
                            "\"evidence\": string"
                            "}],"
                            "\"paper_sections\": [{"
                            "\"section_type\": string,"
                            "\"section_title\": string,"
                            "\"section_summary\": string,"
                            "\"related_electrolyte_indexes\": number[],"
                            "\"evidence_sentences\": string[]"
                            "}]"
                            "}\n\n"
                            "Rules:\n"
                            "- paper_card should summarize the whole paper for discovery and routing.\n"
                            "- topic_keywords should contain 4 to 8 concise research-topic phrases, such as low-temperature electrolyte, anode interface, Li-ion transport, SEI design, quasi-solid electrolyte, full-cell evaluation.\n"
                            "- materials_keywords should contain 4 to 10 concrete chemistry or material-system terms actually studied in this paper, such as LiFSI, LiPF6, FEC, FDMA, TXE, NCM811, graphite, COF-PTHF. Do not include generic words like battery, performance, study, result, paper, electrolyte unless part of a specific phrase.\n"
                            "- keywords should be the merged deduplicated union of topic_keywords and materials_keywords.\n"
                            "- Each electrolyte_record must correspond to one electrolyte formulation or electrolyte family that the paper actually evaluates.\n"
                            "- Decide the number of electrolyte_records from the paper itself. Do not force a fixed number.\n"
                            "- Only create separate electrolyte_records when the electrolyte composition, electrolyte type, or experimental role is meaningfully different.\n"
                            "- If one paper studies one main electrolyte plus several controls, return one record for each experimentally evaluated main/control electrolyte system.\n"
                            "- For each electrolyte_record, match the battery structure, electrolyte-level performance, and full-cell performance to that electrolyte only.\n"
                            "- If one electrolyte is tested in multiple cell configurations, such as coin cell, pouch cell, pouch battery, symmetric cell, Li||Cu, NCM811||Li, or LFP||graphite, create separate cell_records for each distinct cell configuration.\n"
                            "- Each cell_records item must contain the matching battery_structure and only the full-cell or cell-level metrics for that cell configuration.\n"
                            "- Do not mix coin-cell metrics and pouch-cell metrics inside the same cell_records item.\n"
                            "- If cell_records are provided, full_cell_performance at the electrolyte_record level should be either empty or only a minimal compatibility summary. Prefer putting concrete cell metrics into cell_records.\n"
                            "- If a metric belongs to a different electrolyte system, do not attach it to the wrong record.\n"
                            "- temperature must be numeric Celsius only, for example -20 or 25. Never put 0.1C or 0.5C into temperature.\n"
                            "- Use current_density to store test-rate strings such as 0.1C, 0.5C, 1C, 2C, C/2, 0.2 mA cm^-2, or 1 mA cm^-2.\n"
                            "- Preserve explicit chemical composition, ratio, and additive information whenever available.\n"
                            "- Separate electrolyte-level performance from full-cell performance when possible.\n"
                            "- paper_sections must follow the natural order and subsection structure of the paper rather than fixed generic buckets.\n"
                            "- Prefer explicit headings or subsection labels from the paper digest, such as 1, 1.1, 1.2, 2, 2.1, Results, Discussion, or Conclusion.\n"
                            "- Each section_summary must read like a compact research note, not a generic abstract sentence.\n"
                            "- Each section_summary should include at least 3 of these 4 elements whenever supported by the paper digest: (1) research object or design strategy, (2) relevant electrolyte or cell system, (3) key result, metric, or evidence, (4) author conclusion, implication, or limitation.\n"
                            "- Prefer concrete chemistry, cell configuration, temperature, rate, mechanism, and performance numbers over generic wording.\n"
                            "- Do not write empty phrases such as 'this section discusses', 'the authors report', or 'good performance' unless followed by specific content.\n"
                            "- If a section mainly provides motivation, mechanism, or limitation rather than performance data, summarize that function explicitly instead of fabricating metrics.\n"
                            "- Keep each section_summary focused on one semantic unit and do not mix unrelated results from different electrolyte systems into one section.\n"
                            "- Do not use placeholder titles such as Electrolyte Formulations, Performance Summary, or Paper Summary unless the paper itself uses that wording.\n"
                            "- related_electrolyte_indexes must refer to positions in electrolyte_records.\n"
                            "- If the paper provides high-value details for one electrolyte, include them in additional_details. Examples: synthesis method, electrolyte preparation route, interface-construction strategy, key characterization conclusion, decomposition pathway, failure mechanism, compatibility insight.\n"
                            "- Keep additional_details focused and high-value. Prefer 0 to 5 concise items per electrolyte_record.\n"
                            "- paper_evaluation may be a longer paragraph-level evaluation and can reuse the short_summary when that better reflects the paper's overall takeaway.\n"
                            "- Write one short electrolyte_summary sentence for each electrolyte_record, summarizing what that electrolyte is and why it matters in this paper.\n"
                            "- Add one short evaluation sentence that captures the paper's judgment of this electrolyte.\n"
                            "- Keep short_summary under 220 Chinese characters or 140 English words.\n"
                            "- Keep paper_evaluation under 220 Chinese characters or 140 English words.\n"
                            "- Keep electrolyte_summary and evaluation each under 80 Chinese characters or 50 English words.\n"
                            "- Keep detailed_summary under 500 Chinese characters or 320 English words.\n"
                            "- Keep research_objective under 120 Chinese characters or 80 English words.\n"
                            "- If the same electrolyte appears to have two different lithium-ion transference numbers, keep only the best-supported one unless the conditions are explicitly different.\n"
                            "- Do not invent page numbers or chemistry.\n"
                            "- If a field is unknown, return an empty string, empty array, or null.\n\n"
                            f"Title: {title}\n"
                            f"DOI: {doi}\n\n"
                            "Paper digest:\n"
                            f"{paper_digest}"
                        ),
                    },
                ],
                "temperature": 0.0,
                "max_tokens": 1800,
            },
            timeout=180,
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise ExternalAIAnalysisError(_build_provider_http_error("DeepSeek", response)) from exc
        payload = response.json()
        return {
            "status": "success",
            "content": payload.get("choices", [{}])[0].get("message", {}).get("content", "").strip(),
            "tokens_used": (payload.get("usage", {}).get("total_tokens") or 0) + (digest_payload.get("usage", {}).get("total_tokens") or 0),
        }

    def repair_analysis_json(self, raw_content: str) -> Dict[str, Any]:
        if not self.enabled:
            raise ExternalAIAnalysisError("DeepSeek API key is not configured")
        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You repair malformed model output into strict JSON for a battery-paper database. "
                            "Return JSON only. Do not use markdown fences. "
                            "Preserve the original meaning, but normalize the output to this top-level schema: "
                            "{paper_card, electrolyte_records, paper_sections}. "
                            "paper_card should contain: paper_type, research_objective, short_summary, detailed_summary, paper_evaluation, topic_keywords, materials_keywords, keywords. "
                            "electrolyte_records must be an array of objects. "
                            "Each electrolyte_records item should use keys: "
                            "name, electrolyte_type, electrolyte_system, lithium_salt, solvents, additives, ratios, "
                            "battery_structure, electrolyte_performance, full_cell_performance, cell_records, additional_details, "
                            "evaluation, electrolyte_summary, page_num, evidence. "
                            "paper_sections must be an array of objects using keys: "
                            "section_type, section_title, section_summary, related_electrolyte_indexes, evidence_sentences. "
                            "If a field is missing, use an empty string, empty array, empty object, or null."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "Repair the following output into strict JSON in the required schema. "
                            "Do not add explanations.\n\n"
                            f"{raw_content}"
                        ),
                    },
                ],
                "temperature": 0.0,
                "max_tokens": 2200,
            },
            timeout=120,
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            raise ExternalAIAnalysisError(_build_provider_http_error("DeepSeek", response)) from exc
        payload = response.json()
        return {
            "status": "success",
            "content": payload.get("choices", [{}])[0].get("message", {}).get("content", "").strip(),
            "tokens_used": payload.get("usage", {}).get("total_tokens"),
        }


class AppStateStore:
    def __init__(self) -> None:
        _load_dotenv()
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        PDF_PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
        self.pdf_processor = PDFProcessor(extract_images=False, extract_citations=False)
        self.llm = DeepSeekResponder()
        self._ensure_files()
        self._apply_runtime_settings_to_services()
        self._migrate_existing_documents()

    def _ensure_files(self) -> None:
        if not DOCUMENTS_PATH.exists():
            DOCUMENTS_PATH.write_text(
                json.dumps(self._default_runtime_store(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        if not CHAT_HISTORY_PATH.exists():
            CHAT_HISTORY_PATH.write_text(json.dumps({"sessions": []}, ensure_ascii=False, indent=2), encoding="utf-8")
        if not SETTINGS_PATH.exists():
            SETTINGS_PATH.write_text(
                json.dumps(self._default_settings_payload(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def _default_settings_payload(self) -> Dict[str, Any]:
        return {
            "analysis_mode": ANALYSIS_MODE_EXTERNAL,
            "show_agent_debug": False,
            "save_ai_debug_snapshots": False,
            "deepseek_api_key": "",
            "deepseek_model_scale": DEEPSEEK_DEFAULT_MODEL_SCALE,
        }

    def _load_settings_payload(self) -> Dict[str, Any]:
        self._ensure_files()
        raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8", errors="ignore"))
        if not isinstance(raw, dict):
            raw = {}
        payload = self._default_settings_payload()
        payload["analysis_mode"] = self._coerce_analysis_mode(
            raw.get("analysis_mode", ANALYSIS_MODE_EXTERNAL)
        )
        payload["show_agent_debug"] = bool(raw.get("show_agent_debug", False))
        payload["save_ai_debug_snapshots"] = bool(raw.get("save_ai_debug_snapshots", False))
        payload["deepseek_api_key"] = str(raw.get("deepseek_api_key", "") or "").strip()
        payload["deepseek_model_scale"] = self.llm._coerce_model_scale(
            raw.get("deepseek_model_scale", self.llm.model_scale)
        )
        return payload

    def _apply_runtime_settings_to_services(self, payload: Optional[Dict[str, Any]] = None) -> None:
        active_payload = payload or self._load_settings_payload()
        manual_api_key = str(active_payload.get("deepseek_api_key", "") or "").strip()
        if manual_api_key:
            self.llm.set_api_key(manual_api_key)
        else:
            self.llm.set_api_key(os.getenv("DEEPSEEK_API_KEY", "").strip())
        self.llm.set_model_scale(active_payload.get("deepseek_model_scale", DEEPSEEK_DEFAULT_MODEL_SCALE))

    def _mask_api_key(self, api_key: str) -> str:
        key = str(api_key or "").strip()
        if not key:
            return ""
        if len(key) <= 8:
            return "*" * len(key)
        return f"{key[:4]}{'*' * max(len(key) - 8, 4)}{key[-4:]}"

    def _default_runtime_store(self) -> Dict[str, Any]:
        return {
            "documents": [],
            "papers": [],
            "electrolytes": [],
            "sections": [],
        }

    def _load_runtime_store(self) -> Dict[str, Any]:
        self._ensure_files()
        raw = json.loads(DOCUMENTS_PATH.read_text(encoding="utf-8", errors="ignore"))
        if isinstance(raw, list):
            raw = {"documents": raw}
        if not isinstance(raw, dict):
            raw = {}
        store = self._default_runtime_store()
        for key in store:
            value = raw.get(key, store[key])
            store[key] = value if isinstance(value, list) else store[key]
        return store

    def _save_runtime_store(self, store: Dict[str, Any]) -> None:
        payload = self._default_runtime_store()
        for key in payload:
            value = store.get(key, payload[key])
            payload[key] = value if isinstance(value, list) else payload[key]
        DOCUMENTS_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _load_settings(self) -> Dict[str, Any]:
        payload = self._load_settings_payload()
        self._apply_runtime_settings_to_services(payload)
        return {
            "analysis_mode": payload["analysis_mode"],
            "show_agent_debug": payload["show_agent_debug"],
            "save_ai_debug_snapshots": payload["save_ai_debug_snapshots"],
            "external_ai_available": self.llm.enabled,
            "deepseek_api_key_configured": self.llm.enabled,
            "deepseek_api_key_masked": self._mask_api_key(self.llm.api_key),
            "using_manual_deepseek_api_key": bool(payload.get("deepseek_api_key")),
            "deepseek_model_scale": payload["deepseek_model_scale"],
            "deepseek_model_name": self.llm.model,
        }

    def _save_settings(self, settings: Dict[str, Any]) -> None:
        payload = self._load_settings_payload()
        if "analysis_mode" in settings:
            payload["analysis_mode"] = self._coerce_analysis_mode(
                settings.get("analysis_mode", ANALYSIS_MODE_EXTERNAL)
            )
        if "show_agent_debug" in settings:
            payload["show_agent_debug"] = bool(settings.get("show_agent_debug"))
        if "save_ai_debug_snapshots" in settings:
            payload["save_ai_debug_snapshots"] = bool(settings.get("save_ai_debug_snapshots"))
        if "deepseek_api_key" in settings:
            payload["deepseek_api_key"] = str(settings.get("deepseek_api_key") or "").strip()
        if "deepseek_model_scale" in settings:
            payload["deepseek_model_scale"] = self.llm._coerce_model_scale(
                settings.get("deepseek_model_scale", DEEPSEEK_DEFAULT_MODEL_SCALE)
            )
        SETTINGS_PATH.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._apply_runtime_settings_to_services(payload)

    def _load_documents(self) -> List[Dict[str, Any]]:
        documents = self._load_runtime_store().get("documents", [])
        return [self._upgrade_document(doc) for doc in documents]

    def _save_documents(self, documents: List[Dict[str, Any]]) -> None:
        store = self._load_runtime_store()
        upgraded_documents = [self._upgrade_document(document) for document in documents]
        papers, electrolytes, sections = self._rebuild_memory_layers_from_documents(upgraded_documents)
        store["documents"] = upgraded_documents
        store["papers"] = papers
        store["electrolytes"] = electrolytes
        store["sections"] = sections
        self._save_runtime_store(store)

    def _pdf_preview_path(self, document_id: str) -> Path:
        return PDF_PREVIEWS_DIR / f"{document_id}.pdf"

    def _store_pdf_preview(self, document_id: str, content: bytes) -> Path:
        preview_path = self._pdf_preview_path(document_id)
        preview_path.write_bytes(content)
        return preview_path

    def _ensure_document_pdf_preview(self, document: Dict[str, Any]) -> Optional[Path]:
        document_id = str(document.get("id") or "").strip()
        if not document_id:
            return None

        preview_raw = str(document.get("pdf_preview_path") or "").strip()
        preview_path = Path(preview_raw) if preview_raw else self._pdf_preview_path(document_id)
        document["pdf_url"] = f"/api/documents/{document_id}/pdf"

        if preview_path.exists():
            document["pdf_preview_path"] = str(preview_path)
            return preview_path

        source_raw = str(document.get("source") or "").strip()
        if not source_raw:
            return None

        source_path = Path(source_raw)
        if not source_path.exists():
            return None

        preview_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, preview_path)
        document["pdf_preview_path"] = str(preview_path)
        return preview_path

    def _load_papers(self) -> List[Dict[str, Any]]:
        return self._load_runtime_store().get("papers", [])

    def _load_electrolytes(self) -> List[Dict[str, Any]]:
        return self._load_runtime_store().get("electrolytes", [])

    def _load_sections(self) -> List[Dict[str, Any]]:
        return self._load_runtime_store().get("sections", [])

    def _migrate_existing_documents(self) -> None:
        payload = self._load_runtime_store()
        documents = payload.get("documents", [])
        migrated = []
        changed = False
        for document in documents:
            upgraded = self._upgrade_document(document)
            needs_reindex = (
                not upgraded.get("structured_entries")
                or not upgraded.get("analysis", {}).get("performance_metrics")
                or not upgraded.get("metadata", {}).get("electrolyte_evidence")
                or not upgraded.get("analysis", {}).get("formulations")
                or not upgraded.get("metadata", {}).get("formulation_summary")
                or (
                    upgraded.get("metadata", {}).get("analysis_mode") == ANALYSIS_MODE_EXTERNAL
                    and any(entry.get("kind") != "electrolyte_formulation" for entry in upgraded.get("structured_entries", []))
                )
            )
            source = upgraded.get("source")
            if needs_reindex and source and Path(source).exists():
                try:
                    processed = self.pdf_processor.process_pdf(source)
                    preview_path = self._ensure_document_pdf_preview(upgraded) or self._pdf_preview_path(
                        upgraded.get("id") or str(uuid.uuid4())
                    )
                    rebuilt = self._build_document_record(
                        upgraded.get("id") or str(uuid.uuid4()),
                        upgraded.get("filename") or Path(source).name,
                        Path(source),
                        preview_path,
                        processed,
                    )
                    rebuilt["upload_date"] = upgraded.get("upload_date", rebuilt["upload_date"])
                    migrated.append(rebuilt)
                    changed = True
                    continue
                except Exception:
                    pass
            migrated.append(upgraded)
            changed = changed or upgraded != document
        if changed or not payload.get("papers") or not payload.get("electrolytes"):
            self._save_documents(migrated)

    def _upgrade_document(self, document: Dict[str, Any]) -> Dict[str, Any]:
        doc = dict(document)
        doc.setdefault("analysis", {})
        doc.setdefault("analysis_variants", {})
        doc.setdefault("structured_entries", [])
        doc.setdefault("content_snippets", [])
        doc.setdefault("pages", doc.get("page_count", 0))
        doc.setdefault("filename", "")
        doc.setdefault("metadata", {})
        doc.setdefault("keywords", [])
        doc.setdefault("paper_card", None)
        doc.setdefault("electrolyte_records", [])
        doc.setdefault("paper_sections", [])
        doc.setdefault("pdf_preview_path", "")
        if doc.get("id"):
            doc["pdf_url"] = f"/api/documents/{doc['id']}/pdf"
        self._ensure_document_pdf_preview(doc)
        doc["metadata"].setdefault("analysis_mode", ANALYSIS_MODE_EXTERNAL)
        doc["analysis_variants"].setdefault("ai", None)
        if not doc.get("content_snippets") and doc.get("chunks"):
            snippets = []
            for chunk in doc.get("chunks", []):
                text = chunk.get("text", "")
                preview = self._select_preview_sentence(text)
                if preview:
                    snippets.append({
                        "text": preview,
                        "page_num": chunk.get("page_num"),
                        "source": "legacy_chunk",
                    })
            doc["content_snippets"] = snippets[:80]
        self._ensure_document_memory_layers(doc)
        return doc

    def _ensure_document_memory_layers(self, document: Dict[str, Any]) -> None:
        paper_card = document.get("paper_card")
        electrolyte_records = document.get("electrolyte_records")
        paper_sections = document.get("paper_sections")
        if paper_card and electrolyte_records is not None and paper_sections is not None:
            return
        derived_paper_card, derived_electrolytes, derived_sections = self._build_memory_layers_from_document(document)
        document["paper_card"] = paper_card or derived_paper_card
        document["electrolyte_records"] = electrolyte_records or derived_electrolytes
        document["paper_sections"] = paper_sections or derived_sections

    def _rebuild_memory_layers_from_documents(
        self,
        documents: List[Dict[str, Any]],
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
        papers: List[Dict[str, Any]] = []
        electrolytes: List[Dict[str, Any]] = []
        sections: List[Dict[str, Any]] = []
        for document in documents:
            self._ensure_document_memory_layers(document)
            paper_card = document.get("paper_card")
            if paper_card:
                papers.append(paper_card)
            electrolytes.extend(document.get("electrolyte_records", []))
            sections.extend(document.get("paper_sections", []))
        return papers, electrolytes, sections

    def _default_chat_store(self) -> Dict[str, Any]:
        return {"sessions": []}

    def _load_chat_store(self) -> Dict[str, Any]:
        self._ensure_files()
        raw = json.loads(CHAT_HISTORY_PATH.read_text(encoding="utf-8", errors="ignore"))
        if isinstance(raw, dict) and isinstance(raw.get("sessions"), list):
            return {"sessions": [item for item in raw.get("sessions", []) if isinstance(item, dict)]}
        if isinstance(raw, dict) and isinstance(raw.get("messages"), list):
            legacy_messages = [item for item in raw.get("messages", []) if isinstance(item, dict)]
            if legacy_messages:
                now = datetime.now().isoformat()
                return {
                    "sessions": [{
                        "id": "legacy-session",
                        "title": self._derive_chat_title(legacy_messages),
                        "created_at": now,
                        "updated_at": now,
                        "messages": legacy_messages[-20:],
                    }]
                }
        return self._default_chat_store()

    def _save_chat_store(self, store: Dict[str, Any]) -> None:
        CHAT_HISTORY_PATH.write_text(
            json.dumps({"sessions": store.get("sessions", [])}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _derive_chat_title(self, messages: List[Dict[str, Any]]) -> str:
        first_user = next(
            (
                str(item.get("content") or "").strip()
                for item in messages
                if item.get("role") == "user" and str(item.get("content") or "").strip()
            ),
            "",
        )
        if not first_user:
            return "New Chat"
        cleaned = re.sub(r"\s+", " ", first_user).strip()
        cleaned = cleaned.replace("\r", " ").replace("\n", " ")
        for separator in ["。", "！", "？", ".", "!", "?", "，", ",", "；", ";", "：", ":"]:
            if separator in cleaned:
                cleaned = cleaned.split(separator, 1)[0].strip()
                break
        return cleaned[:40] or "New Chat"

    def list_chat_sessions(self) -> List[Dict[str, Any]]:
        store = self._load_chat_store()
        sessions = []
        for session in store.get("sessions", []):
            messages = session.get("messages", [])
            sessions.append({
                "id": session.get("id"),
                "title": session.get("title") or self._derive_chat_title(messages),
                "created_at": session.get("created_at", ""),
                "updated_at": session.get("updated_at", ""),
                "message_count": len(messages),
            })
        sessions.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
        return sessions

    def load_chat_history(self, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        store = self._load_chat_store()
        sessions = store.get("sessions", [])
        if not sessions:
            return []
        if session_id:
            for session in sessions:
                if session.get("id") == session_id:
                    return session.get("messages", [])
            return []
        sessions.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
        return sessions[0].get("messages", [])

    def get_chat_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        store = self._load_chat_store()
        for session in store.get("sessions", []):
            if session.get("id") == session_id:
                messages = session.get("messages", [])
                return {
                    "id": session.get("id"),
                    "title": session.get("title") or self._derive_chat_title(messages),
                    "created_at": session.get("created_at", ""),
                    "updated_at": session.get("updated_at", ""),
                    "messages": messages,
                }
        return None

    def save_chat_history(self, messages: List[Dict[str, Any]], session_id: Optional[str] = None) -> str:
        store = self._load_chat_store()
        sessions = store.get("sessions", [])
        now = datetime.now().isoformat()
        normalized_session_id = str(session_id or uuid.uuid4())
        saved = False
        for session in sessions:
            if session.get("id") == normalized_session_id:
                session["messages"] = messages[-20:]
                session["updated_at"] = now
                session["title"] = self._derive_chat_title(session["messages"])
                saved = True
                break
        if not saved:
            sessions.append({
                "id": normalized_session_id,
                "title": self._derive_chat_title(messages),
                "created_at": now,
                "updated_at": now,
                "messages": messages[-20:],
            })
        self._save_chat_store(store)
        return normalized_session_id

    def clear_chat_history(self, session_id: Optional[str] = None) -> None:
        if not session_id:
            self._save_chat_store(self._default_chat_store())
            return
        store = self._load_chat_store()
        store["sessions"] = [
            session for session in store.get("sessions", [])
            if session.get("id") != session_id
        ]
        self._save_chat_store(store)

    def get_settings(self) -> Dict[str, Any]:
        return self._load_settings()

    def set_analysis_mode(self, mode: str) -> Dict[str, Any]:
        normalized = self._coerce_analysis_mode(mode)
        if normalized == ANALYSIS_MODE_EXTERNAL and not self.llm.enabled:
            raise RuntimeError("AI summary mode requires a configured DEEPSEEK_API_KEY")
        settings = self._load_settings()
        settings["analysis_mode"] = normalized
        self._save_settings(settings)
        return self._load_settings()

    def update_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        next_settings = self._load_settings_payload()
        if "analysis_mode" in updates and updates.get("analysis_mode") is not None:
            next_settings["analysis_mode"] = self._coerce_analysis_mode(updates["analysis_mode"])
        if "show_agent_debug" in updates and updates.get("show_agent_debug") is not None:
            next_settings["show_agent_debug"] = bool(updates["show_agent_debug"])
        if "save_ai_debug_snapshots" in updates and updates.get("save_ai_debug_snapshots") is not None:
            next_settings["save_ai_debug_snapshots"] = bool(updates["save_ai_debug_snapshots"])
        if "deepseek_model_scale" in updates and updates.get("deepseek_model_scale") is not None:
            next_settings["deepseek_model_scale"] = self.llm._coerce_model_scale(
                updates["deepseek_model_scale"]
            )
        if next_settings["analysis_mode"] == ANALYSIS_MODE_EXTERNAL:
            manual_key = str(next_settings.get("deepseek_api_key", "") or "").strip()
            if not (manual_key or self.llm.enabled):
                raise RuntimeError("AI summary mode requires a configured DEEPSEEK_API_KEY")
        self._save_settings(next_settings)
        return self._load_settings()

    def set_deepseek_api_key(self, api_key: str) -> Dict[str, Any]:
        settings = self._load_settings_payload()
        settings["deepseek_api_key"] = str(api_key or "").strip()
        self._save_settings(settings)
        return self._load_settings()

    def clear_deepseek_api_key(self) -> Dict[str, Any]:
        settings = self._load_settings_payload()
        settings["deepseek_api_key"] = ""
        self._save_settings(settings)
        return self._load_settings()

    def list_documents(self) -> List[Dict[str, Any]]:
        documents = self._load_documents()
        documents.sort(key=lambda item: item.get("upload_date", ""), reverse=True)
        return documents

    def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        documents = self._load_documents()
        changed = False
        for document in documents:
            if document.get("id") == document_id:
                before_preview_path = str(document.get("pdf_preview_path") or "")
                before_pdf_url = str(document.get("pdf_url") or "")
                if self._ensure_document_pdf_preview(document) and (
                    str(document.get("pdf_preview_path") or "") != before_preview_path
                    or str(document.get("pdf_url") or "") != before_pdf_url
                ):
                    changed = True
                    if changed:
                        self._save_documents(documents)
                    return document
        return None

    def delete_document(self, document_id: str) -> Dict[str, Any]:
        documents = self._load_documents()
        target = None
        remaining: List[Dict[str, Any]] = []
        for document in documents:
            if document.get("id") == document_id:
                target = document
                continue
            remaining.append(document)

        if not target:
            raise ValueError("Document not found")

        removed_files = 0
        source = target.get("source")
        if source and Path(source).exists():
            Path(source).unlink(missing_ok=True)
            removed_files += 1
        preview_path = target.get("pdf_preview_path")
        if preview_path and Path(preview_path).exists():
            Path(preview_path).unlink(missing_ok=True)
            removed_files += 1

        self._save_documents(remaining)
        return {
            "deleted_document_id": document_id,
            "removed_files": removed_files,
        }

    def get_document_pdf_path(self, document_id: str) -> Optional[Path]:
        document = self.get_document(document_id)
        if not document:
            return None
        preview_path = self._ensure_document_pdf_preview(document)
        if preview_path and preview_path.exists():
            return preview_path
        source_raw = str(document.get("source") or "").strip()
        if not source_raw:
            return None
        source_path = Path(source_raw)
        return source_path if source_path.exists() else None

    def save_upload(
        self,
        original_filename: str,
        content: bytes,
        analysis_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        duplicate = self._check_duplicate_upload(content)
        if duplicate:
            raise ValueError(
                f"Duplicate DOI detected: {duplicate['doi']} already exists in \"{duplicate['title']}\""
            )

        settings = self.get_settings()
        effective_mode = self._coerce_analysis_mode(
            analysis_mode or settings.get("analysis_mode", ANALYSIS_MODE_EXTERNAL)
        )
        if effective_mode == ANALYSIS_MODE_EXTERNAL and not self.llm.enabled:
            raise RuntimeError("AI summary mode requires a configured DEEPSEEK_API_KEY")

        document_id = str(uuid.uuid4())
        stored_filename = f"{document_id}_{Path(original_filename).name}"
        stored_path = UPLOADS_DIR / stored_filename
        stored_path.write_bytes(content)
        preview_path = self._store_pdf_preview(document_id, content)

        processed = self.pdf_processor.process_pdf(str(stored_path))
        document = self._build_document_record(
            document_id,
            stored_filename,
            stored_path,
            preview_path,
            processed,
            analysis_mode=effective_mode,
        )

        documents = [doc for doc in self._load_documents() if doc.get("id") != document_id]
        documents.append(document)
        self._save_documents(documents)
        return document

    def _check_duplicate_upload(self, content: bytes) -> Optional[Dict[str, str]]:
        temp_id = str(uuid.uuid4())
        temp_path = UPLOADS_DIR / f"tmp_{temp_id}.pdf"
        try:
            temp_path.write_bytes(content)
            processed = self.pdf_processor.process_pdf(str(temp_path))
            doi = _extract_doi(processed.full_text)
            if not doi:
                return None
            for document in self._load_documents():
                existing_doi = (document.get("metadata", {}) or {}).get("doi", "")
                if existing_doi and existing_doi.lower() == doi.lower():
                    return {
                        "doi": existing_doi,
                        "title": document.get("title", ""),
                    }
            return None
        finally:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)

    def _build_document_record(
        self,
        document_id: str,
        stored_filename: str,
        stored_path: Path,
        preview_path: Path,
        processed: Any,
        analysis_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        full_text = processed.full_text or ""
        upload_date = datetime.now().isoformat()
        title = (
            processed.metadata.title
            or self._infer_title(full_text)
            or Path(stored_filename).stem
        )
        doi = _extract_doi(full_text)
        snippets = self._build_content_snippets(processed.pages)
        local_summary = self._build_summary(full_text)
        local_keywords = self._extract_keywords(full_text, title)
        effective_mode = self._coerce_analysis_mode(
            analysis_mode or self.get_settings().get("analysis_mode", ANALYSIS_MODE_EXTERNAL)
        )
        external_analysis = None
        if effective_mode == ANALYSIS_MODE_EXTERNAL:
            external_analysis = self._analyze_paper_via_ai_summary(full_text, title, doi)
            if not external_analysis:
                raise RuntimeError("AI full-text analysis failed. Please verify the API key and network access, then retry.")
        snippets = []
        summary = str(external_analysis.get("summary") or "").strip() or local_summary
        keywords = self._normalize_keywords(external_analysis.get("keywords")) or local_keywords
        formulations = self._normalize_ai_electrolyte_records(external_analysis)
        formulation_summary = self._build_formulation_summary(formulations)
        metrics = self._collect_metrics_from_formulations(formulations)
        structure_data = self._select_primary_structure_from_formulations(formulations)
        electrolyte_system = self._select_primary_electrolyte(formulations, structure_data)
        electrolyte_evidence = self._collect_external_evidence_notes(external_analysis, formulations, metrics)
        analysis_electrolyte = {
            "success": bool(electrolyte_system),
            "electrolyte_system": electrolyte_system,
            "confidence": 0.9 if electrolyte_system else 0.0,
            "lithium_salt": formulations[0].get("lithium_salt", []) if formulations else [],
            "solvents": formulations[0].get("solvents", []) if formulations else [],
            "additives": formulations[0].get("additives", []) if formulations else [],
            "source": "external_ai",
        }
        metadata = {
            "research_direction": keywords[:5],
            "material_system": _dedupe(
                [
                    structure_data.get("cell_info", {}).get("cathode", ""),
                    structure_data.get("cell_info", {}).get("anode", ""),
                    electrolyte_system,
                ]
            ),
            "performance_level": self._infer_performance_level(metrics),
            "summary": summary,
            "confidence": 0.9,
            "authors": processed.metadata.author or "",
            "doi": doi,
            "electrolyte_evidence": electrolyte_evidence,
            "formulation_summary": formulation_summary,
            "analysis_mode": effective_mode,
            "paper_type": str(external_analysis.get("paper_type") or "").strip(),
            "research_objective": str(external_analysis.get("research_objective") or "").strip(),
        }
        analysis_variants = {
            "ai": {
                "electrolyte": analysis_electrolyte,
                "battery_structure": structure_data,
                "performance_metrics": metrics,
                "formulations": formulations,
                "summary": summary,
                "paper_type": str(external_analysis.get("paper_type") or "").strip(),
                "research_objective": str(external_analysis.get("research_objective") or "").strip(),
                "electrolyte_evidence": electrolyte_evidence,
                "formulation_summary": formulation_summary,
            },
        }
        analysis = {
            "electrolyte": analysis_electrolyte,
            "battery_structure": structure_data,
            "performance_metrics": metrics,
            "formulations": formulations,
        }

        paper_card = self._normalize_ai_paper_card(
            external_analysis or {},
            document_id=document_id,
            title=title,
            doi=doi,
            filename=stored_filename,
            upload_date=upload_date,
            keywords=keywords,
        )
        paper_card.setdefault("short_summary", summary)
        paper_card.setdefault("detailed_summary", summary)
        if not paper_card.get("paper_evaluation"):
            paper_card["paper_evaluation"] = metadata.get("formulation_summary", "")

        paper_id = paper_card["paper_id"]
        electrolyte_records: List[Dict[str, Any]] = []
        for index, formulation in enumerate(formulations):
            electrolyte_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{paper_id}:electrolyte:{index}:{formulation.get('electrolyte_system', '') or formulation.get('name', '')}"))
            record = dict(formulation)
            record["electrolyte_id"] = electrolyte_id
            record["paper_id"] = paper_id
            record["document_id"] = document_id
            record["title"] = title
            record["doi"] = doi
            record["paper_evaluation"] = record.get("paper_evaluation") or paper_card.get("paper_evaluation", "")
            record["electrolyte_evaluation"] = record.get("electrolyte_evaluation") or record.get("evaluation", "")
            record["related_section_ids"] = []
            record["source_file"] = stored_filename
            record["paper_summary"] = record.get("paper_summary") or paper_card.get("short_summary", "")
            record["vector_text"] = self._build_electrolyte_vector_text(record)
            electrolyte_records.append(record)

        paper_sections = self._normalize_ai_paper_sections(
            external_analysis or {},
            paper_id=paper_id,
            document_id=document_id,
            title=title,
            electrolyte_records=electrolyte_records,
        )
        if not paper_sections:
            temp_document = {
                "id": document_id,
                "title": title,
                "filename": stored_filename,
                "metadata": {
                    **metadata,
                    "paper_id": paper_id,
                    "summary": summary,
                },
                "analysis": analysis,
            }
            paper_sections = self._build_fallback_sections(temp_document, paper_id, electrolyte_records)

        related_section_map = {record["electrolyte_id"]: [] for record in electrolyte_records}
        for section in paper_sections:
            for electrolyte_id in section.get("related_electrolyte_ids", []):
                if electrolyte_id in related_section_map:
                    related_section_map[electrolyte_id].append(section["section_id"])
        for record in electrolyte_records:
            record["related_section_ids"] = related_section_map.get(record["electrolyte_id"], [])
            record["vector_text"] = self._build_electrolyte_vector_text(record)

        paper_card["main_electrolyte_ids"] = [record["electrolyte_id"] for record in electrolyte_records]
        paper_card["section_ids"] = [section["section_id"] for section in paper_sections]
        paper_card["vector_text"] = self._build_paper_card_vector_text(paper_card, electrolyte_records)
        metadata["paper_id"] = paper_id
        metadata["topic_keywords"] = paper_card.get("topic_keywords", [])
        metadata["materials_keywords"] = paper_card.get("materials_keywords", [])
        metadata["summary"] = paper_card.get("short_summary") or paper_card.get("detailed_summary") or metadata.get("summary", "")
        metadata["formulation_summary"] = paper_card.get("paper_evaluation") or metadata.get("formulation_summary", "")
        metadata["research_direction"] = paper_card.get("topic_keywords", [])[:5]
        metadata["material_system"] = _dedupe(
            paper_card.get("materials_keywords", []) + (metadata.get("material_system", []) or [])
        )[:10]
        keywords = paper_card.get("keywords", keywords)

        structured_entries = self._build_structured_entries(
            electrolyte_system if external_analysis else analysis.get("electrolyte", {}).get("electrolyte_system", ""),
            structure_data,
            metrics,
            snippets,
            electrolyte_records,
        )

        return {
              "id": document_id,
              "title": title,
              "filename": stored_filename,
              "source": str(stored_path),
              "pdf_preview_path": str(preview_path),
              "pdf_url": f"/api/documents/{document_id}/pdf",
              "upload_date": upload_date,
              "file_size": round(stored_path.stat().st_size / 1024, 2),
              "page_count": processed.metadata.page_count,
              "pages": processed.metadata.page_count,
              "status": "processed" if processed.is_valid() else "error",
              "keywords": keywords,
            "metadata": metadata,
            "analysis": analysis,
              "analysis_variants": analysis_variants,
              "structured_entries": structured_entries,
              "content_snippets": snippets,
              "full_text": full_text,
              "paper_card": paper_card,
              "electrolyte_records": electrolyte_records,
              "paper_sections": paper_sections,
          }

    def _build_memory_layers_from_document(
        self,
        document: Dict[str, Any],
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
        existing_paper_card = document.get("paper_card")
        if not isinstance(existing_paper_card, dict):
            existing_paper_card = {}
        paper_id = str(
            document.get("metadata", {}).get("paper_id")
            or existing_paper_card.get("paper_id")
            or document.get("id")
            or uuid.uuid4()
        )
        analysis = document.get("analysis", {}) or {}
        metadata = document.get("metadata", {}) or {}
        base_structure = analysis.get("battery_structure", {}) or {}
        base_summary = metadata.get("summary", "") or ""
        title = document.get("title", "")
        doi = metadata.get("doi", "")

        raw_formulations = analysis.get("formulations", []) or []
        electrolyte_records: List[Dict[str, Any]] = []
        for index, item in enumerate(raw_formulations):
            if not isinstance(item, dict):
                continue
            electrolyte_system = str(item.get("electrolyte_system") or item.get("name") or "").strip()
            if not electrolyte_system:
                continue
            electrolyte_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{paper_id}:electrolyte:{index}:{electrolyte_system}"))
            structure = item.get("battery_structure") or base_structure
            record = {
                "electrolyte_id": electrolyte_id,
                "paper_id": paper_id,
                "document_id": document.get("id"),
                "title": title,
                "doi": doi,
                "electrolyte_type": str(item.get("electrolyte_type") or "").strip(),
                "electrolyte_system": electrolyte_system,
                "electrolyte_summary": str(item.get("electrolyte_summary") or "").strip(),
                "lithium_salt": self._normalize_string_list(item.get("lithium_salt")),
                "solvents": self._normalize_string_list(item.get("solvents")),
                "additives": self._normalize_string_list(item.get("additives")),
                "ratios": self._normalize_string_list(item.get("ratios")),
                "battery_structure": structure,
                "electrolyte_performance": item.get("electrolyte_performance") or [],
                "full_cell_performance": item.get("full_cell_performance") or [],
                "cell_records": item.get("cell_records") or [],
                "paper_evaluation": str(item.get("paper_evaluation") or metadata.get("formulation_summary") or "").strip(),
                "electrolyte_evaluation": str(item.get("evaluation") or "").strip(),
                "additional_details": self._normalize_string_list(item.get("additional_details")),
                "related_section_ids": [],
                "source_file": document.get("filename", ""),
                "page_num": self._safe_int(item.get("page_num")),
                "paper_summary": str(item.get("paper_summary") or base_summary).strip(),
                "evidence": str(item.get("evidence") or "").strip(),
            }
            record["vector_text"] = self._build_electrolyte_vector_text(record)
            electrolyte_records.append(record)

        if not electrolyte_records:
            fallback_system = str(analysis.get("electrolyte", {}).get("electrolyte_system") or "").strip()
            if fallback_system:
                electrolyte_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{paper_id}:electrolyte:fallback:{fallback_system}"))
                fallback_record = {
                    "electrolyte_id": electrolyte_id,
                    "paper_id": paper_id,
                    "document_id": document.get("id"),
                    "title": title,
                    "doi": doi,
                    "electrolyte_type": "",
                    "electrolyte_system": fallback_system,
                    "electrolyte_summary": base_summary,
                    "lithium_salt": self._normalize_string_list(analysis.get("electrolyte", {}).get("lithium_salt")),
                    "solvents": self._normalize_string_list(analysis.get("electrolyte", {}).get("solvents")),
                    "additives": self._normalize_string_list(analysis.get("electrolyte", {}).get("additives")),
                    "ratios": [],
                    "battery_structure": base_structure,
                    "electrolyte_performance": [],
                    "full_cell_performance": analysis.get("performance_metrics", []) or [],
                    "cell_records": [],
                    "paper_evaluation": str(metadata.get("formulation_summary") or "").strip(),
                    "electrolyte_evaluation": "",
                    "additional_details": [],
                    "related_section_ids": [],
                    "source_file": document.get("filename", ""),
                    "page_num": None,
                    "paper_summary": base_summary,
                    "evidence": "",
                }
                fallback_record["vector_text"] = self._build_electrolyte_vector_text(fallback_record)
                electrolyte_records.append(fallback_record)

        section_candidates = document.get("paper_sections") or []
        paper_sections: List[Dict[str, Any]] = []
        if section_candidates:
            for index, section in enumerate(section_candidates):
                if not isinstance(section, dict):
                    continue
                section_id = str(section.get("section_id") or uuid.uuid5(uuid.NAMESPACE_URL, f"{paper_id}:section:{index}:{section.get('section_type', '')}:{section.get('section_title', '')}"))
                related_ids = self._normalize_string_list(section.get("related_electrolyte_ids"))
                normalized_section = {
                    "section_id": section_id,
                    "paper_id": paper_id,
                    "document_id": document.get("id"),
                    "section_type": str(section.get("section_type") or "").strip(),
                    "section_title": str(section.get("section_title") or "").strip(),
                    "section_summary": str(section.get("section_summary") or "").strip(),
                    "related_electrolyte_ids": related_ids,
                    "evidence_sentences": self._normalize_string_list(section.get("evidence_sentences")),
                }
                normalized_section["vector_text"] = self._build_paper_section_vector_text(document, normalized_section)
                paper_sections.append(normalized_section)
        else:
            paper_sections = self._build_fallback_sections(document, paper_id, electrolyte_records)

        related_section_map = {record["electrolyte_id"]: [] for record in electrolyte_records}
        for section in paper_sections:
            for electrolyte_id in section.get("related_electrolyte_ids", []):
                if electrolyte_id in related_section_map:
                    related_section_map[electrolyte_id].append(section["section_id"])
        for record in electrolyte_records:
            record["related_section_ids"] = related_section_map.get(record["electrolyte_id"], [])
            record["vector_text"] = self._build_electrolyte_vector_text(record)

        paper_card = existing_paper_card
        publication_year = self._infer_publication_year(title, document.get("filename", ""))
        normalized_paper_card = {
            "paper_id": paper_id,
            "document_id": document.get("id"),
            "title": title,
            "doi": doi,
            "upload_date": document.get("upload_date", ""),
            "publication_year": publication_year,
            "paper_type": str(paper_card.get("paper_type") or metadata.get("paper_type") or "").strip(),
            "research_objective": str(paper_card.get("research_objective") or metadata.get("research_objective") or "").strip(),
            "short_summary": str(paper_card.get("short_summary") or base_summary).strip(),
            "detailed_summary": str(paper_card.get("detailed_summary") or base_summary).strip(),
            "main_electrolyte_ids": [record["electrolyte_id"] for record in electrolyte_records],
            "topic_keywords": self._normalize_keywords(paper_card.get("topic_keywords") or metadata.get("topic_keywords") or []),
            "materials_keywords": self._normalize_keywords(paper_card.get("materials_keywords") or metadata.get("materials_keywords") or metadata.get("material_system") or []),
            "keywords": [],
            "paper_evaluation": str(paper_card.get("paper_evaluation") or metadata.get("formulation_summary") or "").strip(),
            "section_ids": [section["section_id"] for section in paper_sections],
        }
        normalized_paper_card["keywords"] = _dedupe(
            normalized_paper_card["topic_keywords"]
            + normalized_paper_card["materials_keywords"]
            + self._normalize_keywords(paper_card.get("keywords") or document.get("keywords") or [])
        )[:12]
        if not normalized_paper_card["topic_keywords"]:
            normalized_paper_card["topic_keywords"] = normalized_paper_card["keywords"][:6]
        normalized_paper_card["vector_text"] = self._build_paper_card_vector_text(normalized_paper_card, electrolyte_records)
        document.setdefault("metadata", {})
        document["metadata"]["paper_id"] = paper_id
        document["metadata"]["topic_keywords"] = normalized_paper_card["topic_keywords"]
        document["metadata"]["materials_keywords"] = normalized_paper_card["materials_keywords"]
        return normalized_paper_card, electrolyte_records, paper_sections

    def _build_paper_card_vector_text(
        self,
        paper_card: Dict[str, Any],
        electrolyte_records: List[Dict[str, Any]],
    ) -> str:
        electrolyte_families = ", ".join(
            _dedupe(
                [
                    record.get("electrolyte_system", "")
                    for record in electrolyte_records
                    if record.get("electrolyte_system")
                ]
            )[:6]
        )
        top_claims: List[str] = []
        for record in electrolyte_records[:4]:
            metrics = self._metrics_to_summary(
                (record.get("electrolyte_performance") or [])[:2] + (record.get("full_cell_performance") or [])[:2]
            )
            if metrics:
                top_claims.append(f"{record.get('electrolyte_system', '')}: {metrics}")
        parts = [
            f"Title: {paper_card.get('title', '')}",
            f"Research objective: {paper_card.get('research_objective', '')}",
            f"Short summary: {paper_card.get('short_summary', '')}",
            f"Paper evaluation: {paper_card.get('paper_evaluation', '')}",
            f"Keywords: {', '.join(paper_card.get('keywords', []))}",
            f"Main electrolyte families: {electrolyte_families}",
            f"Major performance claims: {' | '.join(top_claims)}",
        ]
        return " ".join(part for part in parts if part and not part.endswith(": "))

    def _build_paper_section_vector_text(
        self,
        document: Dict[str, Any],
        section: Dict[str, Any],
    ) -> str:
        parts = [
            f"Paper title: {document.get('title', '')}",
            f"Section type: {section.get('section_type', '')}",
            f"Section title: {section.get('section_title', '')}",
            f"Section summary: {section.get('section_summary', '')}",
            f"Evidence: {' | '.join(section.get('evidence_sentences', []))}",
        ]
        return " ".join(part for part in parts if part and not part.endswith(": "))

    def _build_fallback_sections(
        self,
        document: Dict[str, Any],
        paper_id: str,
        electrolyte_records: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        metadata = document.get("metadata", {}) or {}
        summary_candidates = [
            metadata.get("detailed_summary"),
            metadata.get("summary"),
            metadata.get("formulation_summary"),
            metadata.get("research_objective"),
        ]
        source_text = ""
        for candidate in summary_candidates:
            cleaned_candidate = self._clean_generated_summary_text(
                str(candidate or "").strip(),
                title=document.get("title", ""),
                max_chars=4000,
            )
            if cleaned_candidate:
                source_text = cleaned_candidate
                break
        if not source_text:
            return []

        sentence_parts = [
            part.strip()
            for part in re.split(r"(?<=[。！？.!?])\s+|\n+", source_text)
            if part.strip()
        ]
        chunks: List[str] = []
        current = ""
        for part in sentence_parts:
            if not current:
                current = part
                continue
            if len(current) + len(part) + 1 <= 320:
                current = f"{current} {part}".strip()
            else:
                chunks.append(current)
                current = part
        if current:
            chunks.append(current)

        built_sections: List[Dict[str, Any]] = []
        related_ids = [record["electrolyte_id"] for record in electrolyte_records]
        for index, section_summary in enumerate(chunks[:8]):
            section_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{paper_id}:fallback-section:{index}"))
            section = {
                "section_id": section_id,
                "paper_id": paper_id,
                "document_id": document.get("id"),
                "section_type": "paper_subsection",
                "section_title": f"章节 {index + 1}",
                "section_summary": section_summary,
                "related_electrolyte_ids": related_ids,
                "evidence_sentences": [],
            }
            section["vector_text"] = self._build_paper_section_vector_text(document, section)
            built_sections.append(section)
        return built_sections

    def _infer_publication_year(self, title: str, filename: str) -> Optional[int]:
        for text in [title, filename]:
            for match in re.finditer(r"\b(19|20)\d{2}\b", text or ""):
                value = int(match.group(0))
                if 1900 <= value <= datetime.now().year + 1:
                    return value
        return None

    def _coerce_analysis_mode(self, mode: str) -> str:
        return ANALYSIS_MODE_EXTERNAL

    def _analyze_paper_via_ai_summary(
        self,
        full_text: str,
        title: str,
        doi: str,
    ) -> Optional[Dict[str, Any]]:
        if not self.llm.enabled:
            raise ExternalAIAnalysisError("DeepSeek provider is not configured")
        cleaned_text = self._prepare_paper_for_ai_summary(full_text)
        if not cleaned_text:
            raise ExternalAIAnalysisError("The paper text could not be prepared for AI summary analysis")
        llm_result = self.llm.analyze_paper(cleaned_text, title=title, doi=doi)
        raw_content = llm_result.get("content", "")
        parsed = self._parse_llm_electrolyte_json(raw_content)
        if not parsed and self.llm.enabled and raw_content:
            try:
                repaired_result = self.llm.repair_analysis_json(raw_content)
                repaired_content = repaired_result.get("content", "")
                parsed = self._parse_llm_electrolyte_json(repaired_content)
                if parsed:
                    raw_content = repaired_content
            except Exception:
                parsed = None
        if not parsed:
            debug_path = self._write_ai_debug_snapshot(title, doi, raw_content)
            if debug_path:
                raise ExternalAIAnalysisError(
                    f"AI summary returned a response, but it was not valid JSON in the expected schema. Raw response saved to {debug_path}"
                )
            raise ExternalAIAnalysisError(
                "AI summary returned a response, but it was not valid JSON in the expected schema."
            )
        return parsed

    def _write_ai_debug_snapshot(self, title: str, doi: str, raw_content: str) -> str:
        if not self._load_settings_payload().get("save_ai_debug_snapshots", False):
            return ""
        safe_title = re.sub(r"[^A-Za-z0-9._-]+", "_", (title or doi or "paper").strip())[:60] or "paper"
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        debug_path = RUNTIME_DIR / f"ai_summary_debug_{safe_title}_{timestamp}.txt"
        payload = [
            f"title: {title}",
            f"doi: {doi}",
            "",
            raw_content or "<empty>",
        ]
        debug_path.write_text("\n".join(payload), encoding="utf-8", errors="ignore")
        return str(debug_path)

    def _prepare_paper_for_ai_summary(self, full_text: str) -> str:
        if not full_text:
            return ""
        text = full_text.replace("\r", "\n")
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = self._strip_front_matter_noise(text)
        references_match = re.search(
            r"(?im)^\s*(references|bibliography|works cited|literature cited|acknowledg(?:e)?ments?|supporting information|supplementary materials?)\s*$",
            text,
        )
        if references_match and references_match.start() > len(text) * 0.45:
            text = text[:references_match.start()]
        cleaned_lines = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                cleaned_lines.append("")
                continue
            if self._is_non_body_line(stripped):
                continue
            cleaned_lines.append(stripped)
        cleaned = "\n".join(cleaned_lines)
        cleaned = self._strip_reference_like_blocks(cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        return cleaned[:120000]

    def _strip_front_matter_noise(self, text: str) -> str:
        if not text:
            return ""
        abstract_match = re.search(r"(?im)^\s*(abstract|summary)\s*:?\s*$", text)
        intro_match = re.search(r"(?im)^\s*(?:1\s*\.?\s*)?(introduction|background)\s*$", text)
        candidates = [match.start() for match in [abstract_match, intro_match] if match]
        if candidates:
            first_start = min(candidates)
            if 0 < first_start < len(text) * 0.35:
                return text[first_start:]
        return text

    def _looks_like_author_line(self, line: str) -> bool:
        stripped = line.strip()
        normalized = _normalize_text(stripped)
        if not stripped or not normalized:
            return False
        if re.search(r"(correspondence|equal contribution|supporting information|article recommendations|read online|cite this)", normalized):
            return True
        if re.search(r"[@#*†‡§]", stripped):
            return True
        comma_count = stripped.count(",")
        semicolon_count = stripped.count(";")
        proper_name_hits = len(re.findall(r"\b[A-Z][a-z]{1,20}\b", stripped))
        lower_word_hits = len(re.findall(r"\b[a-z]{3,}\b", stripped))
        if (comma_count + semicolon_count) >= 2 and proper_name_hits >= 4 and lower_word_hits <= proper_name_hits:
            return True
        if re.fullmatch(r"(?:[A-Z][a-z]+(?:\s+[A-Z]\.)?(?:\s+[A-Z][a-z]+)?(?:,\s*|$)){3,}", stripped):
            return True
        return False

    def _clean_generated_summary_text(self, text: str, *, title: str = "", max_chars: Optional[int] = None) -> str:
        if not text:
            return ""
        normalized_title = _normalize_text(title)
        cleaned_lines: List[str] = []
        for raw_line in str(text).replace("\r", "\n").splitlines():
            line = raw_line.strip()
            normalized = _normalize_text(line)
            if not normalized:
                continue
            if normalized_title and normalized == normalized_title:
                continue
            if normalized in {"abstract", "summary", "keywords"}:
                continue
            if re.search(r"(cite this|read online|supporting information|article recommendations|received|accepted|published online|correspondence)", normalized):
                continue
            if self._looks_like_author_line(line):
                continue
            cleaned_lines.append(line)
        cleaned = " ".join(cleaned_lines)
        cleaned = re.sub(r"(?i)\babstract\b\s*[:：-]?\s*", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" \t\r\n-,:;|")
        if max_chars and len(cleaned) > max_chars:
            cleaned = cleaned[:max_chars].rstrip(" ,;:|")
        return cleaned

    def _is_non_body_line(self, line: str) -> bool:
        normalized = _normalize_text(line)
        if not normalized:
            return True
        if _is_noise_line(line):
            return True
        if len(normalized) < 8:
            return True
        if re.fullmatch(r"[\d\s\-\.,/()]+", line):
            return True
        if re.search(r"(copyright|all rights reserved|open access|creative commons|e-issn|issn|received:|accepted:|published online)", normalized):
            return True
        if re.search(r"(www\.|https?://|@)", normalized):
            return True
        if re.search(r"(cite this|read online|article recommendations|supporting information)", normalized):
            return True
        if re.match(r"^\s*\[\d+\]\s+", line):
            return True
        if re.match(r"^\s*\d+\.\s+[A-Z][a-z]+", line):
            return True
        if re.search(r"\bet al\.\b", line) and re.search(r"\(\d{4}\)", line):
            return True
        if re.search(r"^\s*(page|figure|table|scheme|chapter)\s+\d+", normalized):
            return True
        if re.search(r"\b(vol|volume|issue|no\.|pp\.|pages?)\b", normalized) and len(normalized) < 80:
            return True
        if re.search(r"\b(doi|journal|nano-micro lett|advanced energy materials|energy storage materials)\b", normalized) and len(normalized) < 120:
            return True
        alpha_count = len(re.findall(r"[a-z]", normalized))
        upper_ratio = sum(1 for ch in line if ch.isupper()) / max(1, sum(1 for ch in line if ch.isalpha()))
        if alpha_count > 0 and upper_ratio > 0.8 and len(normalized) < 80:
            return True
        digit_ratio = sum(1 for ch in normalized if ch.isdigit()) / max(1, len(normalized))
        if digit_ratio > 0.35 and len(re.findall(r"[a-z\u4e00-\u9fff]", normalized)) < 12:
            return True
        return False

    def _strip_reference_like_blocks(self, text: str) -> str:
        lines = text.splitlines()
        kept: List[str] = []
        reference_streak = 0
        for line in lines:
            stripped = line.strip()
            if not stripped:
                if reference_streak >= 3:
                    reference_streak = 0
                    continue
                kept.append("")
                continue
            is_reference_like = bool(
                re.match(r"^\[\d+\]\s+", stripped)
                or re.match(r"^\d+\.\s+[A-Z]", stripped)
                or (
                    re.search(r"\bet al\.\b", stripped)
                    and re.search(r"\(\d{4}\)", stripped)
                )
                or (
                    re.search(r"\bdoi\b", stripped, re.IGNORECASE)
                    and re.search(r"\d{4}", stripped)
                )
            )
            if is_reference_like:
                reference_streak += 1
                continue
            reference_streak = 0
            kept.append(line)
        return "\n".join(kept)

    def _normalize_keywords(self, raw_keywords: Any) -> List[str]:
        if not isinstance(raw_keywords, list):
            return []
        return _dedupe([str(item).strip() for item in raw_keywords if str(item).strip()])[:12]

    def _normalize_external_formulations(self, analysis_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        formulations: List[Dict[str, Any]] = []
        for role, key in [("primary", "primary_formulations"), ("control", "control_formulations")]:
            raw_items = analysis_payload.get(key, [])
            if not isinstance(raw_items, list):
                continue
            for item in raw_items[:3]:
                if not isinstance(item, dict):
                    continue
                electrolyte_system = str(item.get("electrolyte_system") or item.get("name") or "").strip()
                if not electrolyte_system:
                    continue
                formulations.append({
                    "role": role,
                    "name": str(item.get("name") or "").strip(),
                    "electrolyte_system": electrolyte_system,
                    "lithium_salt": self._normalize_string_list(item.get("lithium_salt")),
                    "solvents": self._normalize_string_list(item.get("solvents")),
                    "additives": self._normalize_string_list(item.get("additives")),
                    "page_num": self._safe_int(item.get("page_num")),
                    "evidence": str(item.get("evidence") or "").strip()[:700],
                })
        deduped: List[Dict[str, Any]] = []
        seen = set()
        for formulation in formulations:
            signature = self._normalize_formulation_signature(formulation)
            if signature in seen:
                continue
            seen.add(signature)
            deduped.append(formulation)
            if len(deduped) >= 3:
                break
        return deduped

    def _normalize_ai_electrolyte_records(self, analysis_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        raw_items = analysis_payload.get("electrolyte_records", [])
        if not isinstance(raw_items, list):
            return []
        records: List[Dict[str, Any]] = []
        seen = set()
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            electrolyte_system = str(item.get("electrolyte_system") or item.get("name") or "").strip()
            if not electrolyte_system:
                continue
            record = {
                "name": str(item.get("name") or "").strip(),
                "electrolyte_type": str(item.get("electrolyte_type") or "").strip(),
                "electrolyte_system": electrolyte_system,
                "lithium_salt": self._normalize_string_list(item.get("lithium_salt")),
                "solvents": self._normalize_string_list(item.get("solvents")),
                "additives": self._normalize_string_list(item.get("additives")),
                "ratios": self._normalize_string_list(item.get("ratios")),
                "battery_structure": self._normalize_external_structure(item.get("battery_structure"), []),
                "electrolyte_performance": self._normalize_external_metrics(item.get("electrolyte_performance")),
                "full_cell_performance": self._normalize_external_metrics(item.get("full_cell_performance")),
                "cell_records": [],
                "additional_details": self._normalize_string_list(item.get("additional_details")),
                "paper_summary": str(analysis_payload.get("summary") or "").strip(),
                "paper_evaluation": str(analysis_payload.get("paper_evaluation") or "").strip(),
                "electrolyte_summary": str(item.get("electrolyte_summary") or "").strip(),
                "evaluation": str(item.get("evaluation") or "").strip(),
                "page_num": self._safe_int(item.get("page_num")),
                "evidence": str(item.get("evidence") or "").strip()[:700],
            }
            record["cell_records"] = self._normalize_ai_cell_records(
                item.get("cell_records"),
                fallback_structure=record["battery_structure"],
                fallback_metrics=record["full_cell_performance"],
                fallback_label=record["electrolyte_system"],
            )
            if record["cell_records"]:
                merged_cell_metrics: List[Dict[str, Any]] = []
                for cell_record in record["cell_records"]:
                    merged_cell_metrics.extend(cell_record.get("full_cell_performance", []))
                record["full_cell_performance"] = self._resolve_metric_conflicts(merged_cell_metrics)
            record["vector_text"] = self._build_electrolyte_vector_text(record)
            signature = self._normalize_formulation_signature(record)
            if signature in seen:
                continue
            seen.add(signature)
            records.append(record)
        return records

    def _normalize_ai_cell_records(
        self,
        raw_cell_records: Any,
        *,
        fallback_structure: Dict[str, Any],
        fallback_metrics: List[Dict[str, Any]],
        fallback_label: str,
    ) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        if isinstance(raw_cell_records, list):
            for index, item in enumerate(raw_cell_records):
                if not isinstance(item, dict):
                    continue
                structure = self._normalize_external_structure(item.get("battery_structure"), [])
                metrics = self._normalize_external_metrics(item.get("full_cell_performance"))
                label = str(item.get("label") or "").strip() or self._infer_cell_record_label(structure, index, fallback_label)
                if not metrics and not any(structure.get(key) for key in ["cell_info", "electrodes", "separator"]):
                    continue
                normalized.append({
                    "label": label,
                    "battery_structure": structure,
                    "full_cell_performance": metrics,
                })

        if normalized:
            return normalized

        if fallback_metrics or fallback_structure:
            return [{
                "label": self._infer_cell_record_label(fallback_structure, 0, fallback_label),
                "battery_structure": fallback_structure,
                "full_cell_performance": fallback_metrics,
            }]
        return []

    def _infer_cell_record_label(
        self,
        structure: Dict[str, Any],
        index: int,
        fallback_label: str,
    ) -> str:
        cell_info = structure.get("cell_info", {}) if isinstance(structure, dict) else {}
        electrodes = structure.get("electrodes", {}) if isinstance(structure, dict) else {}
        cell_type = str(cell_info.get("cell_type") or "").strip()
        cathode = str(electrodes.get("cathode") or cell_info.get("cathode") or "").strip()
        anode = str(electrodes.get("anode") or cell_info.get("anode") or "").strip()
        pair = " / ".join([part for part in [cathode, anode] if part])
        return pair or cell_type or fallback_label or f"Cell {index + 1}"

    def _normalize_ai_paper_card(
        self,
        analysis_payload: Dict[str, Any],
        *,
        document_id: str,
        title: str,
        doi: str,
        filename: str,
        upload_date: str,
        keywords: List[str],
    ) -> Dict[str, Any]:
        raw_card = analysis_payload.get("paper_card", {})
        if not isinstance(raw_card, dict):
            raw_card = {}
        paper_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"paper:{doi or title or document_id}"))
        card = {
            "paper_id": paper_id,
            "document_id": document_id,
            "title": title,
            "doi": doi,
            "upload_date": upload_date,
            "publication_year": self._infer_publication_year(title, filename),
            "paper_type": str(raw_card.get("paper_type") or analysis_payload.get("paper_type") or "").strip(),
            "research_objective": str(raw_card.get("research_objective") or analysis_payload.get("research_objective") or "").strip(),
            "short_summary": str(raw_card.get("short_summary") or analysis_payload.get("summary") or "").strip(),
            "detailed_summary": str(raw_card.get("detailed_summary") or analysis_payload.get("detailed_summary") or raw_card.get("short_summary") or analysis_payload.get("summary") or "").strip(),
            "main_electrolyte_ids": [],
            "topic_keywords": self._normalize_keywords(raw_card.get("topic_keywords") or analysis_payload.get("topic_keywords") or []),
            "materials_keywords": self._normalize_keywords(raw_card.get("materials_keywords") or analysis_payload.get("materials_keywords") or []),
            "keywords": [],
            "paper_evaluation": str(raw_card.get("paper_evaluation") or analysis_payload.get("paper_evaluation") or "").strip(),
            "section_ids": [],
        }
        card["short_summary"] = self._clean_generated_summary_text(
            card.get("short_summary", ""),
            title=title,
            max_chars=420,
        )
        card["detailed_summary"] = self._clean_generated_summary_text(
            card.get("detailed_summary", ""),
            title=title,
            max_chars=1400,
        )
        card["paper_evaluation"] = self._clean_generated_summary_text(
            card.get("paper_evaluation", ""),
            title=title,
            max_chars=420,
        )
        if not card["short_summary"]:
            card["short_summary"] = card["detailed_summary"]
        if not card["detailed_summary"]:
            card["detailed_summary"] = card["short_summary"]
        if not card["paper_evaluation"] or len(card["paper_evaluation"]) < 40:
            card["paper_evaluation"] = card["short_summary"] or card["detailed_summary"]
        merged_keywords = (
            card["topic_keywords"]
            + card["materials_keywords"]
            + self._normalize_keywords(raw_card.get("keywords") or analysis_payload.get("keywords") or keywords)
        )
        card["keywords"] = _dedupe([item for item in merged_keywords if item])[:12]
        if not card["topic_keywords"]:
            card["topic_keywords"] = card["keywords"][:6]
        return card

    def _normalize_ai_paper_sections(
        self,
        analysis_payload: Dict[str, Any],
        *,
        paper_id: str,
        document_id: str,
        title: str,
        electrolyte_records: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        raw_sections = analysis_payload.get("paper_sections", [])
        if not isinstance(raw_sections, list):
            return []
        sections: List[Dict[str, Any]] = []
        for index, item in enumerate(raw_sections):
            if not isinstance(item, dict):
                continue
            related_indexes = item.get("related_electrolyte_indexes") or []
            related_ids: List[str] = []
            if isinstance(related_indexes, list):
                for raw_index in related_indexes:
                    safe_index = self._safe_int(raw_index)
                    if safe_index is None or safe_index < 0 or safe_index >= len(electrolyte_records):
                        continue
                    related_ids.append(electrolyte_records[safe_index]["electrolyte_id"])
            section = {
                "section_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{paper_id}:section:{index}:{item.get('section_type', '')}:{item.get('section_title', '')}")),
                "paper_id": paper_id,
                "document_id": document_id,
                "section_type": str(item.get("section_type") or "paper_subsection").strip(),
                "section_title": self._clean_generated_summary_text(
                    str(item.get("section_title") or "").strip(),
                    title=title,
                    max_chars=160,
                ),
                "section_summary": self._clean_generated_summary_text(
                    str(item.get("section_summary") or "").strip(),
                    title=title,
                    max_chars=1000,
                ),
                "related_electrolyte_ids": related_ids,
                "evidence_sentences": self._normalize_string_list(item.get("evidence_sentences")),
            }
            if not section["section_title"]:
                section["section_title"] = f"章节 {index + 1}"
            if not section["section_summary"]:
                continue
            section["vector_text"] = " ".join(
                part for part in [
                    f"Paper title: {title}",
                    f"Section type: {section['section_type']}",
                    f"Section title: {section['section_title']}",
                    f"Section summary: {section['section_summary']}",
                    f"Evidence: {' | '.join(section['evidence_sentences'])}",
                ]
                if part and not part.endswith(": ")
            )
            sections.append(section)
        return sections

    def _build_electrolyte_vector_text(self, record: Dict[str, Any]) -> str:
        structure = record.get("battery_structure", {}).get("cell_info", {})
        electrolyte_metrics = self._metrics_to_summary(record.get("electrolyte_performance", []))
        full_cell_metrics = self._metrics_to_summary(record.get("full_cell_performance", []))
        cell_summaries = []
        for cell_record in record.get("cell_records", [])[:6]:
            if not isinstance(cell_record, dict):
                continue
            cell_info = (cell_record.get("battery_structure") or {}).get("cell_info", {})
            label = str(cell_record.get("label") or "").strip()
            metrics_summary = self._metrics_to_summary(cell_record.get("full_cell_performance", []))
            cell_summaries.append(
                " / ".join(
                    part for part in [
                        label,
                        str(cell_info.get("cell_type") or "").strip(),
                        str(cell_info.get("cathode") or "").strip(),
                        str(cell_info.get("anode") or "").strip(),
                        metrics_summary,
                    ]
                    if part
                )
            )
        parts = [
            f"Paper summary: {record.get('paper_summary', '')}",
            f"Paper evaluation: {record.get('paper_evaluation', '')}",
            f"Electrolyte type: {record.get('electrolyte_type', '')}",
            f"Electrolyte system: {record.get('electrolyte_system', '')}",
            f"Electrolyte summary: {record.get('electrolyte_summary', '')}",
            f"Lithium salt: {', '.join(record.get('lithium_salt', []))}",
            f"Solvents: {', '.join(record.get('solvents', []))}",
            f"Additives: {', '.join(record.get('additives', []))}",
            f"Ratios: {', '.join(record.get('ratios', []))}",
            f"Additional details: {' | '.join(record.get('additional_details', []))}",
            (
                "Battery structure: "
                f"cell_type={structure.get('cell_type', '')}; cathode={structure.get('cathode', '')}; "
                f"anode={structure.get('anode', '')}; separator={structure.get('separator', '')}; "
                f"electrolyte={structure.get('electrolyte', '')}"
                ),
                f"Electrolyte performance: {electrolyte_metrics}",
                f"Full-cell performance: {full_cell_metrics}",
                f"Cell records: {' | '.join(cell_summaries)}",
                f"Evaluation: {record.get('electrolyte_evaluation', '') or record.get('evaluation', '')}",
                f"Evidence: {record.get('evidence', '')}",
            ]
        return " ".join(part for part in parts if part and not part.endswith(": "))

    def _metrics_to_summary(self, metrics: List[Dict[str, Any]]) -> str:
        texts = []
        for metric in metrics:
            text = _format_metric(metric)
            if text:
                texts.append(text)
        return " | ".join(texts)

    def _collect_metrics_from_formulations(self, formulations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        metrics: List[Dict[str, Any]] = []
        for formulation in formulations:
            metrics.extend(formulation.get("electrolyte_performance", []))
            metrics.extend(formulation.get("full_cell_performance", []))
        return self._merge_metrics(metrics, [])

    def _select_primary_structure_from_formulations(self, formulations: List[Dict[str, Any]]) -> Dict[str, Any]:
        for formulation in formulations:
            structure = formulation.get("battery_structure")
            if structure and structure.get("cell_info"):
                return structure
        return {
            "cell_info": {
                "cell_type": "unknown",
                "anode": "Unknown",
                "cathode": "Unknown",
                "separator": "",
                "electrolyte": "",
                "configuration": "",
                "assembly_procedure": "",
                "confidence": 0.0,
            },
            "electrodes": {"cathode": "Unknown", "anode": "Unknown", "confidence": 0.0},
            "separator": {"material": "", "confidence": 0.0},
            "test_conditions": [],
            "confidence": 0.0,
            "identified_sections": [],
            "error_message": None,
        }

    def _normalize_external_metrics(self, raw_metrics: Any) -> List[Dict[str, Any]]:
        if not isinstance(raw_metrics, list):
            return []
        metrics: List[Dict[str, Any]] = []
        seen = set()
        for item in raw_metrics[:20]:
            if not isinstance(item, dict):
                continue
            metric_type = str(item.get("metric_type") or "").strip()
            value = _safe_float(item.get("value"))
            if not metric_type or value is None:
                continue
            metric = {
                "metric_type": metric_type,
                "value": value,
                "unit": str(item.get("unit") or "").strip(),
                "condition": str(item.get("condition") or item.get("evidence") or "").strip()[:300],
                "temperature": _safe_float(item.get("temperature")),
                "voltage_range": str(item.get("voltage_range") or "").strip(),
                "cycle_number": self._safe_int(item.get("cycle_number")),
                "current_density": str(item.get("current_density") or "").strip(),
                "confidence": _safe_float(item.get("confidence")) or 0.9,
                "page_num": self._safe_int(item.get("page_num")),
            }
            key = (
                metric["metric_type"],
                metric["value"],
                metric["unit"],
                metric["page_num"],
                metric["cycle_number"],
                metric["voltage_range"],
            )
            if key in seen:
                continue
            seen.add(key)
            metrics.append(metric)
        return self._resolve_metric_conflicts(metrics)

    def _resolve_metric_conflicts(self, metrics: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        resolved: List[Dict[str, Any]] = []
        seen = set()
        single_value_metric_patterns = [
            "transference",
            "transport number",
            "tli",
            "li+ transference",
            "migration number",
        ]
        for metric in sorted(metrics, key=lambda item: item.get("confidence", 0), reverse=True):
            metric_type_norm = _normalize_text(str(metric.get("metric_type") or ""))
            condition_norm = _normalize_text(str(metric.get("condition") or ""))
            weak_key = (
                metric_type_norm,
                metric.get("temperature"),
                metric.get("cycle_number"),
                _normalize_text(str(metric.get("current_density") or "")),
                _normalize_text(str(metric.get("voltage_range") or "")),
                condition_norm,
            )
            single_value_key = (
                metric_type_norm,
                metric.get("temperature"),
                metric.get("cycle_number"),
            )
            if weak_key in seen:
                continue
            if any(pattern in metric_type_norm for pattern in single_value_metric_patterns):
                if single_value_key in seen:
                    continue
                seen.add(single_value_key)
            seen.add(weak_key)
            resolved.append(metric)
        return resolved

    def _normalize_external_structure(self, raw_structure: Any, formulations: List[Dict[str, Any]]) -> Dict[str, Any]:
        raw_structure = raw_structure if isinstance(raw_structure, dict) else {}
        raw_conditions = raw_structure.get("test_conditions", [])
        test_conditions = []
        if isinstance(raw_conditions, list):
            for item in raw_conditions[:8]:
                if not isinstance(item, dict):
                    continue
                test_conditions.append({
                    "temperature": str(item.get("temperature") or "").strip(),
                    "temperature_min": _safe_float(item.get("temperature_min")),
                    "temperature_max": _safe_float(item.get("temperature_max")),
                    "voltage_window": str(item.get("voltage_window") or "").strip(),
                    "voltage_min": _safe_float(item.get("voltage_min")),
                    "voltage_max": _safe_float(item.get("voltage_max")),
                    "cycle_rate": str(item.get("cycle_rate") or "").strip(),
                    "protocol": str(item.get("protocol") or "").strip(),
                    "cycle_number": self._safe_int(item.get("cycle_number")),
                    "current_density": str(item.get("current_density") or "").strip(),
                    "confidence": _safe_float(item.get("confidence")) or 0.9,
                    "evidence": str(item.get("evidence") or "").strip()[:300],
                })
        electrolyte_system = formulations[0].get("electrolyte_system", "") if formulations else ""
        return {
            "cell_info": {
                "cell_type": str(raw_structure.get("cell_type") or "").strip() or "unknown",
                "anode": str(raw_structure.get("anode") or "").strip() or "Unknown",
                "cathode": str(raw_structure.get("cathode") or "").strip() or "Unknown",
                "separator": str(raw_structure.get("separator") or "").strip(),
                "electrolyte": str(raw_structure.get("electrolyte") or "").strip() or electrolyte_system,
                "configuration": str(raw_structure.get("configuration") or "").strip(),
                "assembly_procedure": str(raw_structure.get("assembly_procedure") or "").strip(),
                "confidence": _safe_float(raw_structure.get("confidence")) or 0.9,
            },
            "electrodes": {
                "cathode": str(raw_structure.get("cathode") or "").strip() or "Unknown",
                "anode": str(raw_structure.get("anode") or "").strip() or "Unknown",
                "cathode_composition": "",
                "anode_composition": "",
                "cathode_thickness": None,
                "anode_thickness": None,
                "cathode_mass_loading": None,
                "anode_mass_loading": None,
                "cathode_doping": None,
                "anode_doping": None,
                "confidence": _safe_float(raw_structure.get("confidence")) or 0.9,
            },
            "separator": {
                "material": str(raw_structure.get("separator") or "").strip(),
                "material_type": "",
                "thickness": None,
                "porosity": None,
                "manufacturer": "",
                "confidence": _safe_float(raw_structure.get("confidence")) or 0.9,
            },
            "test_conditions": test_conditions,
            "confidence": _safe_float(raw_structure.get("confidence")) or 0.9,
            "identified_sections": [],
            "error_message": None,
        }

    def _merge_structure_data(
        self,
        raw_structure: Any,
        local_structure_data: Dict[str, Any],
        formulations: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        external_structure = self._normalize_external_structure(raw_structure, formulations)
        merged = json.loads(json.dumps(local_structure_data, ensure_ascii=False))
        merged.setdefault("cell_info", {})
        merged.setdefault("electrodes", {})
        merged.setdefault("separator", {})
        merged.setdefault("test_conditions", [])

        for key in ["cell_type", "anode", "cathode", "separator", "electrolyte", "configuration", "assembly_procedure"]:
            external_value = str(external_structure.get("cell_info", {}).get(key) or "").strip()
            local_value = str(merged.get("cell_info", {}).get(key) or "").strip()
            if external_value and external_value.lower() not in {"unknown", "none"}:
                merged["cell_info"][key] = external_value
            elif not local_value:
                merged["cell_info"][key] = external_value

        for key in ["cathode", "anode", "cathode_composition", "anode_composition"]:
            external_value = str(external_structure.get("electrodes", {}).get(key) or "").strip()
            local_value = str(merged.get("electrodes", {}).get(key) or "").strip()
            if external_value and external_value.lower() not in {"unknown", "none"}:
                merged["electrodes"][key] = external_value
            elif not local_value:
                merged["electrodes"][key] = external_value

        if external_structure.get("separator", {}).get("material"):
            merged["separator"]["material"] = external_structure["separator"]["material"]
        if external_structure.get("test_conditions"):
            merged["test_conditions"] = self._merge_test_conditions(
                external_structure.get("test_conditions", []),
                merged.get("test_conditions", []),
            )
        merged["confidence"] = max(
            _safe_float(external_structure.get("confidence")) or 0.0,
            _safe_float(merged.get("confidence")) or 0.0,
        )
        return merged

    def _merge_test_conditions(
        self,
        external_conditions: List[Dict[str, Any]],
        local_conditions: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        merged: List[Dict[str, Any]] = []
        seen = set()
        for item in external_conditions + local_conditions:
            if not isinstance(item, dict):
                continue
            key = (
                str(item.get("temperature") or ""),
                str(item.get("voltage_window") or ""),
                str(item.get("cycle_rate") or ""),
                self._safe_int(item.get("cycle_number")),
                str(item.get("current_density") or ""),
            )
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
        return merged[:8]

    def _merge_metrics(
        self,
        external_metrics: List[Dict[str, Any]],
        local_metrics: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        merged: List[Dict[str, Any]] = []
        seen = set()
        for metric in external_metrics + local_metrics:
            if not isinstance(metric, dict):
                continue
            key = (
                str(metric.get("metric_type") or ""),
                _safe_float(metric.get("value")),
                str(metric.get("unit") or ""),
                self._safe_int(metric.get("page_num")),
                self._safe_int(metric.get("cycle_number")),
                str(metric.get("voltage_range") or ""),
            )
            if not key[0] or key[1] is None or key in seen:
                continue
            seen.add(key)
            merged.append(metric)
        return merged[:30]

    def _select_primary_electrolyte(
        self,
        formulations: List[Dict[str, Any]],
        structure_data: Dict[str, Any],
    ) -> str:
        if formulations:
            return str(formulations[0].get("electrolyte_system") or "").strip()
        return str(structure_data.get("cell_info", {}).get("electrolyte") or "").strip()

    def _collect_external_evidence_notes(
        self,
        analysis_payload: Dict[str, Any],
        formulations: List[Dict[str, Any]],
        metrics: List[Dict[str, Any]],
    ) -> List[str]:
        notes = []
        raw_notes = analysis_payload.get("evidence_notes", [])
        if isinstance(raw_notes, list):
            notes.extend(str(item).strip() for item in raw_notes if str(item).strip())
        notes.extend(item.get("evidence", "") for item in formulations if item.get("evidence"))
        notes.extend(item.get("condition", "") for item in metrics if item.get("condition"))
        return _dedupe([note[:700] for note in notes if note])[:8]

    def _build_formulation_summary(self, formulations: List[Dict[str, Any]]) -> str:
        return " | ".join(
            item.get("electrolyte_system", "")
            for item in formulations
            if item.get("electrolyte_system")
        )[:1200]

    def _normalize_string_list(self, value: Any) -> List[str]:
        if isinstance(value, list):
            return _dedupe([str(item).strip() for item in value if str(item).strip()])
        if isinstance(value, str) and value.strip():
            return [value.strip()]
        return []

    def _safe_int(self, value: Any) -> Optional[int]:
        try:
            if value is None or value == "":
                return None
            return int(float(value))
        except (TypeError, ValueError):
            return None

    def _sanitize_llm_json_candidate(self, candidate: str) -> str:
        sanitized = (candidate or "").strip().lstrip("\ufeff")
        sanitized = re.sub(r"^```(?:json)?\s*", "", sanitized, flags=re.IGNORECASE)
        sanitized = re.sub(r"\s*```$", "", sanitized)
        sanitized = sanitized.replace("\u201c", '"').replace("\u201d", '"')
        sanitized = sanitized.replace("\u2018", "'").replace("\u2019", "'")
        sanitized = re.sub(r",(\s*[}\]])", r"\1", sanitized)
        return sanitized.strip()

    def _extract_balanced_json_candidates(self, content: str) -> List[str]:
        candidates: List[str] = []
        stack: List[str] = []
        start_index: Optional[int] = None
        in_string = False
        escaped = False
        pairs = {"{": "}", "[": "]"}

        for index, char in enumerate(content):
            if in_string:
                if escaped:
                    escaped = False
                    continue
                if char == "\\":
                    escaped = True
                    continue
                if char == '"':
                    in_string = False
                continue

            if char == '"':
                in_string = True
                continue

            if char in pairs:
                if not stack:
                    start_index = index
                stack.append(pairs[char])
                continue

            if stack and char == stack[-1]:
                stack.pop()
                if not stack and start_index is not None:
                    candidates.append(content[start_index:index + 1])
                    start_index = None

        return candidates

    def _coerce_llm_analysis_schema(self, data: Any) -> Optional[Dict[str, Any]]:
        if isinstance(data, list):
            if all(isinstance(item, dict) for item in data):
                return {
                    "paper_card": {},
                    "electrolyte_records": data,
                    "paper_sections": [],
                }
            return None

        if not isinstance(data, dict):
            return None

        normalized = dict(data)
        alias_map = {
            "paper_summary": "summary",
            "objective": "research_objective",
            "research_goal": "research_objective",
            "study_objective": "research_objective",
            "paper_judgment": "paper_evaluation",
            "sections": "paper_sections",
            "detailed_sections": "paper_sections",
        }
        for source_key, target_key in alias_map.items():
            if not normalized.get(target_key) and normalized.get(source_key):
                normalized[target_key] = normalized.get(source_key)

        if not normalized.get("paper_card"):
            normalized["paper_card"] = {
                "paper_type": normalized.get("paper_type", ""),
                "research_objective": normalized.get("research_objective", ""),
                "short_summary": normalized.get("summary", ""),
                "detailed_summary": normalized.get("detailed_summary", normalized.get("summary", "")),
                "paper_evaluation": normalized.get("paper_evaluation", ""),
                "topic_keywords": normalized.get("topic_keywords", []),
                "materials_keywords": normalized.get("materials_keywords", []),
                "keywords": normalized.get("keywords", []),
            }
        elif not isinstance(normalized.get("paper_card"), dict):
            normalized["paper_card"] = {}

        record_keys = [
            "electrolyte_records",
            "electrolytes",
            "electrolyte_formulations",
            "formulations",
            "records",
            "items",
        ]
        records_value: Any = normalized.get("electrolyte_records")
        if records_value is None:
            for key in record_keys[1:]:
                value = normalized.get(key)
                if isinstance(value, list):
                    records_value = value
                    break
                if isinstance(value, dict):
                    records_value = [value]
                    break
        elif isinstance(records_value, dict):
            records_value = [records_value]

        if records_value is not None:
            if not isinstance(records_value, list):
                return None
            normalized["electrolyte_records"] = [item for item in records_value if isinstance(item, dict)]

        if "electrolyte_records" not in normalized:
            looks_like_record = any(
                normalized.get(key)
                for key in [
                    "electrolyte_system",
                    "electrolyte_type",
                    "lithium_salt",
                    "solvents",
                    "additives",
                    "electrolyte_summary",
                    "battery_structure",
                ]
            )
            if looks_like_record:
                normalized["electrolyte_records"] = [{
                    "name": normalized.get("name", ""),
                    "electrolyte_type": normalized.get("electrolyte_type", ""),
                    "electrolyte_system": normalized.get("electrolyte_system", ""),
                    "lithium_salt": normalized.get("lithium_salt", []),
                    "solvents": normalized.get("solvents", []),
                    "additives": normalized.get("additives", []),
                    "ratios": normalized.get("ratios", []),
                    "battery_structure": normalized.get("battery_structure", {}),
                    "electrolyte_performance": normalized.get("electrolyte_performance", []),
                    "full_cell_performance": normalized.get("full_cell_performance", []),
                    "cell_records": normalized.get("cell_records", []),
                    "additional_details": normalized.get("additional_details", []),
                    "evaluation": normalized.get("evaluation", ""),
                    "electrolyte_summary": normalized.get("electrolyte_summary", ""),
                    "page_num": normalized.get("page_num"),
                    "evidence": normalized.get("evidence", ""),
                }]

        if "electrolyte_records" not in normalized:
            return None
        section_value: Any = normalized.get("paper_sections")
        if section_value is None:
            section_value = normalized.get("sections", [])
        if isinstance(section_value, dict):
            section_value = [section_value]
        normalized["paper_sections"] = [item for item in (section_value or []) if isinstance(item, dict)]
        return normalized

    def _parse_llm_electrolyte_json(self, content: str) -> Optional[Dict[str, Any]]:
        if not content:
            return None
        stripped = content.strip()
        json_candidates: List[str] = [stripped]
        json_candidates.extend(
            match.group(1)
            for match in re.finditer(r"```(?:json)?\s*([\s\S]*?)```", stripped, re.IGNORECASE)
        )
        json_candidates.extend(self._extract_balanced_json_candidates(stripped))

        seen = set()
        for candidate in json_candidates:
            sanitized = self._sanitize_llm_json_candidate(candidate)
            if not sanitized or sanitized in seen:
                continue
            seen.add(sanitized)
            try:
                data = json.loads(sanitized)
            except json.JSONDecodeError:
                continue
            coerced = self._coerce_llm_analysis_schema(data)
            if coerced:
                return coerced
        return None

    def _infer_title(self, text: str) -> str:
        for line in text.splitlines()[:12]:
            clean = line.strip()
            if len(clean) > 20 and not _is_noise_line(clean):
                return clean[:220]
        return ""

    def _build_summary(self, full_text: str) -> str:
        sentences = [s for s in _split_sentences(full_text[:8000]) if not _is_noise_line(s)]
        return " ".join(sentences[:4])[:1200]

    def _select_preview_sentence(self, text: str) -> str:
        sentences = _split_sentences(text)
        for sentence in sentences:
            if not _is_noise_line(sentence):
                return sentence[:500]
        compact = _normalize_text(text)
        return compact[:500]

    def _build_content_snippets(self, pages: List[Any]) -> List[Dict[str, Any]]:
        snippets: List[Dict[str, Any]] = []
        for page in pages:
            page_num = getattr(page, "page_num", None)
            for sentence in _split_sentences(getattr(page, "text", "")):
                if _is_noise_line(sentence):
                    continue
                sentence_norm = _normalize_text(sentence)
                if len(sentence_norm) < 40:
                    continue
                snippets.append({
                    "text": sentence[:600],
                    "page_num": page_num,
                    "source": "content",
                    "tokens": _tokenize(sentence),
                })
        return snippets[:300]

    def _build_structured_entries(
        self,
        electrolyte_system: str,
        structure_data: Dict[str, Any],
        metrics: List[Dict[str, Any]],
        snippets: List[Dict[str, Any]],
        formulations: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        entries: List[Dict[str, Any]] = []
        for formulation in formulations:
            formulation_text = formulation.get("vector_text") or formulation.get("electrolyte_system") or formulation.get("evidence", "")
            if not formulation_text:
                continue
            entries.append({
                "kind": "electrolyte_formulation",
                "text": formulation_text,
                "page_num": formulation.get("page_num"),
                "tokens": _tokenize(" ".join([
                    formulation_text,
                    " ".join(formulation.get("lithium_salt", [])),
                    " ".join(formulation.get("solvents", [])),
                    " ".join(formulation.get("additives", [])),
                    " ".join(formulation.get("ratios", [])),
                    formulation.get("evaluation", ""),
                ])),
                "metadata": {
                    "evidence": formulation.get("evidence", ""),
                    "electrolyte_type": formulation.get("electrolyte_type", ""),
                    "document_details": {
                        "battery_structure": formulation.get("battery_structure", {}),
                        "electrolyte_performance": formulation.get("electrolyte_performance", []),
                        "full_cell_performance": formulation.get("full_cell_performance", []),
                        "evaluation": formulation.get("evaluation", ""),
                    },
                },
            })
        if not entries and electrolyte_system:
            entries.append({
                "kind": "electrolyte_formulation",
                "text": f"Electrolyte system: {electrolyte_system}",
                "page_num": None,
                "tokens": _tokenize(electrolyte_system),
                "metadata": {},
            })
        return entries

    def _extract_keywords(self, full_text: str, title: str) -> List[str]:
        tokens = _tokenize(f"{title} {full_text[:12000]}")
        counts = Counter(t for t in tokens if len(t) > 2 and t not in STOPWORDS)
        return [token for token, _ in counts.most_common(12)]

    def _infer_performance_level(self, metrics: List[Dict[str, Any]]) -> str:
        low_temp_scores = 0
        for metric in metrics:
            temperature = _safe_float(metric.get("temperature"))
            if temperature is not None and temperature <= -20:
                low_temp_scores += 1
            if metric.get("cycle_number") and metric["cycle_number"] >= 200:
                low_temp_scores += 1
        if low_temp_scores >= 3:
            return "advanced"
        if low_temp_scores >= 1:
            return "promising"
        return "reported"

    def _score_retrieval_text(
        self,
        query_terms: List[str],
        query_norm: str,
        text: str,
        *,
        bonus: float = 0.0,
    ) -> float:
        text_norm = _normalize_text(text)
        if not text_norm:
            return 0.0
        score = _cosine_like_score(query_terms, _tokenize(text))
        score += _keyword_bonus(query_norm, text_norm)
        score += bonus
        return round(score, 4)

    def _coerce_layers(self, filters: Dict[str, Any]) -> List[str]:
        raw_layers = filters.get("layers") or filters.get("layer") or []
        if isinstance(raw_layers, str):
            raw_layers = [raw_layers]
        allowed = {"electrolyte", "paper", "section"}
        layers = [str(item).strip().lower() for item in raw_layers if str(item).strip().lower() in allowed]
        return layers or ["electrolyte", "paper"]

    def _coerce_scope_list(self, value: Any) -> List[str]:
        if isinstance(value, str):
            return [value] if value.strip() else []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return []

    def _build_electrolyte_result(self, record: Dict[str, Any], score: float) -> Dict[str, Any]:
        return {
            "document_id": record.get("document_id"),
            "paper_id": record.get("paper_id"),
            "electrolyte_id": record.get("electrolyte_id"),
            "text_preview": (
                record.get("electrolyte_summary")
                or record.get("electrolyte_system")
                or record.get("vector_text", "")
            )[:500],
            "text": record.get("vector_text", ""),
            "source_file": record.get("source_file", ""),
            "page_num": record.get("page_num"),
            "vector_score": score,
            "keyword_score": score,
            "hybrid_score": score,
            "metadata": {
                "title": record.get("title"),
                "kind": "electrolyte_record",
                "layer": "electrolyte",
                "summary": record.get("paper_summary", ""),
                "doi": record.get("doi", ""),
                "electrolyte_system": record.get("electrolyte_system", ""),
                "document_details": {
                    "battery_structure": record.get("battery_structure", {}),
                    "electrolyte_performance": record.get("electrolyte_performance", []),
                    "full_cell_performance": record.get("full_cell_performance", []),
                    "evaluation": record.get("electrolyte_evaluation", ""),
                    "paper_evaluation": record.get("paper_evaluation", ""),
                    "additional_details": record.get("additional_details", []),
                },
            },
        }

    def _build_paper_result(self, paper: Dict[str, Any], score: float) -> Dict[str, Any]:
        return {
            "document_id": paper.get("document_id"),
            "paper_id": paper.get("paper_id"),
            "text_preview": (
                paper.get("short_summary")
                or paper.get("research_objective")
                or paper.get("vector_text", "")
            )[:500],
            "text": paper.get("vector_text", ""),
            "source_file": "",
            "page_num": None,
            "vector_score": score,
            "keyword_score": score,
            "hybrid_score": score,
            "metadata": {
                "title": paper.get("title"),
                "kind": "paper_card",
                "layer": "paper",
                "summary": paper.get("short_summary", ""),
                "doi": paper.get("doi", ""),
                "paper_type": paper.get("paper_type", ""),
                "research_objective": paper.get("research_objective", ""),
            },
        }

    def _build_section_result(
        self,
        section: Dict[str, Any],
        paper_lookup: Dict[str, Dict[str, Any]],
        score: float,
    ) -> Dict[str, Any]:
        paper = paper_lookup.get(section.get("paper_id"), {})
        return {
            "document_id": section.get("document_id"),
            "paper_id": section.get("paper_id"),
            "section_id": section.get("section_id"),
            "text_preview": (
                section.get("section_summary")
                or " | ".join(section.get("evidence_sentences", []))
                or section.get("vector_text", "")
            )[:500],
            "text": section.get("vector_text", ""),
            "source_file": "",
            "page_num": None,
            "vector_score": score,
            "keyword_score": score,
            "hybrid_score": score,
            "metadata": {
                "title": paper.get("title", ""),
                "kind": "paper_section",
                "layer": "section",
                "summary": section.get("section_summary", ""),
                "doi": paper.get("doi", ""),
                "section_type": section.get("section_type", ""),
                "section_title": section.get("section_title", ""),
                "related_electrolyte_ids": section.get("related_electrolyte_ids", []),
            },
        }

    def _dedupe_retrieval_results(
        self,
        results: List[Dict[str, Any]],
        *,
        score_threshold: float = 0.6,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        sorted_results = sorted(results, key=lambda row: row.get("hybrid_score", 0), reverse=True)
        deduped: List[Dict[str, Any]] = []
        seen = set()
        for item in sorted_results:
            if float(item.get("hybrid_score", 0.0)) < score_threshold:
                continue
            key = (
                item.get("metadata", {}).get("layer", ""),
                item.get("paper_id") or item.get("document_id") or "",
                item.get("electrolyte_id") or item.get("section_id") or item.get("text_preview", ""),
            )
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
            if limit and len(deduped) >= limit:
                break
        return deduped

    def _retrieve_electrolytes(
        self,
        query_terms: List[str],
        query_norm: str,
        filters: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        document_id_filter = filters.get("document_id")
        paper_scope = set(self._coerce_scope_list(filters.get("paper_id_scope")))
        for record in self._load_electrolytes():
            if document_id_filter and record.get("document_id") != document_id_filter:
                continue
            if paper_scope and record.get("paper_id") not in paper_scope:
                continue
            score = self._score_retrieval_text(query_terms, query_norm, record.get("vector_text", ""), bonus=0.2)
            if score > 0:
                results.append(self._build_electrolyte_result(record, score))
        return results

    def _retrieve_papers(
        self,
        query_terms: List[str],
        query_norm: str,
        filters: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        document_id_filter = filters.get("document_id")
        paper_scope = set(self._coerce_scope_list(filters.get("paper_id_scope")))
        for paper in self._load_papers():
            if document_id_filter and paper.get("document_id") != document_id_filter:
                continue
            if paper_scope and paper.get("paper_id") not in paper_scope:
                continue
            score = self._score_retrieval_text(query_terms, query_norm, paper.get("vector_text", ""), bonus=0.12)
            if score > 0:
                results.append(self._build_paper_result(paper, score))
        return results

    def _retrieve_sections(
        self,
        query_terms: List[str],
        query_norm: str,
        filters: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        paper_scope = set(self._coerce_scope_list(filters.get("paper_id_scope")))
        if not paper_scope:
            return []
        paper_lookup = {paper.get("paper_id"): paper for paper in self._load_papers()}
        results: List[Dict[str, Any]] = []
        for section in self._load_sections():
            if section.get("paper_id") not in paper_scope:
                continue
            score = self._score_retrieval_text(query_terms, query_norm, section.get("vector_text", ""), bonus=0.08)
            if score > 0:
                results.append(self._build_section_result(section, paper_lookup, score))
        return results

    def search_documents(
        self,
        query: str,
        material_type: str = "",
        performance_level: str = "",
        date_from: str = "",
        date_to: str = "",
        page: int = 1,
        page_size: int = 10,
    ) -> Tuple[List[Dict[str, Any]], int]:
        documents = self._load_documents()
        filtered = []
        for doc in documents:
            if material_type:
                joined = _normalize_text(" ".join([
                    doc.get("title", ""),
                    doc.get("metadata", {}).get("summary", ""),
                    json.dumps(doc.get("analysis", {}), ensure_ascii=False),
                    json.dumps(doc.get("paper_card", {}), ensure_ascii=False),
                    json.dumps(doc.get("electrolyte_records", []), ensure_ascii=False),
                ]))
                if _normalize_text(material_type) not in joined:
                    continue
            if performance_level and doc.get("metadata", {}).get("performance_level") != performance_level:
                continue
            if date_from and doc.get("upload_date", "") < date_from:
                continue
            if date_to and doc.get("upload_date", "") > date_to:
                continue
            filtered.append(doc)

        if query.strip():
            query_terms = _tokenize(query)
            query_norm = _normalize_text(query)
            scored = []
            for doc in filtered:
                combined = " ".join([
                    doc.get("title", ""),
                    " ".join(doc.get("keywords", [])),
                    doc.get("metadata", {}).get("summary", ""),
                    json.dumps(doc.get("paper_card", {}), ensure_ascii=False),
                    json.dumps(doc.get("electrolyte_records", []), ensure_ascii=False),
                ])
                score = _cosine_like_score(query_terms, _tokenize(combined))
                score += _keyword_bonus(query_norm, _normalize_text(combined))
                if score > 0:
                    new_doc = dict(doc)
                    new_doc["_score"] = round(score, 4)
                    filtered_summary = self.retrieve(
                        query,
                        top_k=3,
                        filters={
                            "document_id": doc.get("id"),
                            "layers": ["electrolyte", "paper"],
                        },
                    )
                    if filtered_summary["results"]:
                        new_doc["metadata"] = dict(new_doc.get("metadata", {}))
                        new_doc["metadata"]["summary"] = filtered_summary["results"][0]["text_preview"]
                    scored.append(new_doc)
            filtered = sorted(scored, key=lambda item: item.get("_score", 0), reverse=True)
        else:
            filtered.sort(key=lambda item: item.get("upload_date", ""), reverse=True)

        total = len(filtered)
        start = (page - 1) * page_size
        return filtered[start:start + page_size], total

    def retrieve(self, query: str, top_k: int = 5, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        filters = filters or {}
        query_terms = _tokenize(query)
        query_norm = _normalize_text(query)
        layers = self._coerce_layers(filters)
        results: List[Dict[str, Any]] = []
        if "electrolyte" in layers:
            results.extend(self._retrieve_electrolytes(query_terms, query_norm, filters))
        if "paper" in layers:
            results.extend(self._retrieve_papers(query_terms, query_norm, filters))
        if "section" in layers:
            results.extend(self._retrieve_sections(query_terms, query_norm, filters))

        limit = None if top_k <= 0 else max(top_k, 50)
        score_threshold = 0.35 if layers == ["section"] else (0.6 if results else 0.0)
        deduped = self._dedupe_retrieval_results(
            results,
            score_threshold=score_threshold,
            limit=limit,
        )
        avg_score = sum(float(item["hybrid_score"]) for item in deduped) / len(deduped) if deduped else 0.0
        return {
            "results": deduped,
            "stats": {
                "total_results": len(deduped),
                "query_time_ms": 0,
                "avg_score": round(avg_score, 4),
                "search_type": "three_layer_hybrid",
                "layers": layers,
                "paper_scope": self._coerce_scope_list(filters.get("paper_id_scope")),
            },
        }

    def get_stats(self) -> Dict[str, int]:
        documents = self._load_documents()
        total_metrics = sum(len(doc.get("analysis", {}).get("performance_metrics", [])) for doc in documents)
        total_formulations = sum(len(doc.get("analysis", {}).get("formulations", [])) for doc in documents)
        processing = sum(1 for doc in documents if doc.get("status") == "processing")
        return {
            "total_documents": len(documents),
            "total_metrics": total_metrics,
            "total_formulations": total_formulations,
            "processing_documents": processing,
        }

    def list_formulations(
        self,
        document_id: str = "",
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        items: List[Dict[str, Any]] = []
        electrolytes = self._load_electrolytes()
        sections_by_document: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for section in self._load_sections():
            if not isinstance(section, dict):
                continue
            doc_id = str(section.get("document_id") or "").strip()
            section_id = str(section.get("section_id") or "").strip()
            if not doc_id or not section_id:
                continue
            sections_by_document.setdefault(doc_id, {})[section_id] = section
        if electrolytes:
            for record in electrolytes:
                if document_id and record.get("document_id") != document_id:
                    continue
                related_sections = []
                for section_id in record.get("related_section_ids", []) or []:
                    section = sections_by_document.get(str(record.get("document_id") or ""), {}).get(str(section_id))
                    if not section:
                        continue
                    related_sections.append({
                        "section_id": section.get("section_id"),
                        "section_type": section.get("section_type", ""),
                        "section_title": section.get("section_title", ""),
                        "section_summary": section.get("section_summary", ""),
                        "evidence_sentences": section.get("evidence_sentences", []),
                    })
                items.append({
                    "document_id": record.get("document_id"),
                    "document_title": record.get("title"),
                    "paper_id": record.get("paper_id"),
                    "electrolyte_id": record.get("electrolyte_id"),
                    "doi": record.get("doi", ""),
                    "source_file": record.get("source_file", ""),
                    "evaluation": record.get("electrolyte_evaluation", ""),
                    "related_sections": related_sections,
                    **record,
                })
        else:
            for document in self._load_documents():
                if document_id and document.get("id") != document_id:
                    continue
                for formulation in document.get("analysis", {}).get("formulations", []):
                    items.append({
                        "document_id": document.get("id"),
                        "document_title": document.get("title"),
                        "doi": document.get("metadata", {}).get("doi", ""),
                        "source_file": document.get("filename"),
                        **formulation,
                    })
        items.sort(key=lambda item: (item.get("document_title", ""), item.get("page_num") or 0))
        total = len(items)
        start = (page - 1) * page_size
        return {
            "formulations": items[start:start + page_size],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def clear_library(self) -> Dict[str, int]:
        documents = self._load_documents()
        removed_documents = len(documents)
        removed_files = 0
        for document in documents:
            source = document.get("source")
            if source and Path(source).exists():
                Path(source).unlink(missing_ok=True)
                removed_files += 1
            preview_path = document.get("pdf_preview_path")
            if preview_path and Path(preview_path).exists():
                Path(preview_path).unlink(missing_ok=True)
                removed_files += 1
        self._save_documents([])
        self.clear_chat_history()
        return {
            "removed_documents": removed_documents,
            "removed_files": removed_files,
        }

    def chat(
        self,
        query: str,
        context: str = "",
        use_history: bool = True,
        session_id: Optional[str] = None,
        reasoning_enabled: bool = False,
    ) -> Dict[str, Any]:
        from backend.chat_graph import run_chat_graph

        history = self.load_chat_history(session_id=session_id) if use_history else []
        response = run_chat_graph(
            self,
            query=query,
            context=context,
            history=history,
            reasoning_enabled=reasoning_enabled,
        )
        if use_history:
            updated = history + [
                {"role": "user", "content": query},
                {
                    "role": "assistant",
                    "content": response["content"],
                    "source_documents": response.get("source_documents", []),
                    "agent_plan": response.get("agent_plan", {}),
                },
            ]
            saved_session_id = self.save_chat_history(updated, session_id=session_id)
            response["session_id"] = saved_session_id
        return response



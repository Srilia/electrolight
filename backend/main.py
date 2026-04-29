from __future__ import annotations

import json
import logging
from importlib import import_module
from typing import Any, Dict, Literal, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from backend.app_state import AppStateStore
from backend.chat_graph import run_chat_graph_stream


logger = logging.getLogger(__name__)


app = FastAPI(
    title="Battery Materials RAG API",
    version="0.1.0",
    description="Business API for the frontend plus Phase 2/3 tool routes.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

store = AppStateStore()


def _try_include_router(module_name: str) -> None:
    try:
        module = import_module(module_name)
        app.include_router(module.router)
    except Exception as exc:
        logger.warning("Skipping optional router %s: %s", module_name, exc)


for optional_router in [
    "backend.api.tools",
    "backend.api.image_analyzer",
    "backend.api.material_identifier",
    "backend.api.metric_parser",
    "backend.api.battery_structure",
]:
    _try_include_router(optional_router)


class SearchRequest(BaseModel):
    query: str = ""
    material_type: Optional[str] = ""
    performance_level: Optional[str] = ""
    date_from: Optional[str] = ""
    date_to: Optional[str] = ""
    page: int = 1
    page_size: int = 10


class RetrieveRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, alias="top_k")
    filters: Optional[Dict[str, Any]] = None


class ChatRequest(BaseModel):
    query: str
    context: Optional[str] = ""
    use_history: bool = True
    session_id: Optional[str] = None
    reasoning_enabled: bool = False


class AnalysisModeRequest(BaseModel):
    analysis_mode: Literal["external_ai"]


class SettingsUpdateRequest(BaseModel):
    analysis_mode: Optional[Literal["external_ai"]] = None
    show_agent_debug: Optional[bool] = None
    save_ai_debug_snapshots: Optional[bool] = None
    deepseek_model_scale: Optional[Literal["flash", "pro"]] = None


class DeepSeekApiKeyRequest(BaseModel):
    api_key: str = ""


@app.get("/api/health")
async def health_check() -> Dict[str, str]:
    return {"status": "ok", "service": "battery-materials-rag-api"}


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        record = store.save_upload(file.filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {
        "file_id": record["id"],
        "filename": record["filename"],
        "analysis_mode": record.get("metadata", {}).get("analysis_mode", "external_ai"),
        "status": "success",
        "message": f"Uploaded and indexed {record['filename']}",
    }


@app.get("/api/settings")
async def get_settings() -> Dict[str, Any]:
    return store.get_settings()


@app.post("/api/settings/analysis_mode")
async def set_analysis_mode(payload: AnalysisModeRequest) -> Dict[str, Any]:
    try:
        return store.set_analysis_mode(payload.analysis_mode)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/settings")
async def update_settings(payload: SettingsUpdateRequest) -> Dict[str, Any]:
    try:
        return store.update_settings(payload.model_dump(exclude_none=True))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/settings/deepseek_api_key")
async def set_deepseek_api_key(payload: DeepSeekApiKeyRequest) -> Dict[str, Any]:
    return store.set_deepseek_api_key(payload.api_key)


@app.delete("/api/settings/deepseek_api_key")
async def clear_deepseek_api_key() -> Dict[str, Any]:
    return store.clear_deepseek_api_key()


@app.get("/api/documents")
async def list_documents(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
) -> Dict[str, Any]:
    documents = store.list_documents()
    total = len(documents)
    start = (page - 1) * page_size
    end = start + page_size
    sliced = documents[start:end]
    sanitized = [
        {
            key: value
            for key, value in document.items()
            if key not in {"full_text", "chunks", "citations"}
        }
        for document in sliced
    ]
    return {
        "documents": sanitized,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.get("/api/documents/{document_id}")
async def get_document(document_id: str) -> Dict[str, Any]:
    document = store.get_document(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        key: value
        for key, value in document.items()
        if key != "chunks"
    }


@app.delete("/api/documents/{document_id}")
async def delete_document(document_id: str) -> Dict[str, Any]:
    try:
        result = store.delete_document(document_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "success", **result}


@app.get("/api/documents/{document_id}/pdf")
async def get_document_pdf(document_id: str) -> FileResponse:
    pdf_path = store.get_document_pdf_path(document_id)
    if not pdf_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{pdf_path.name}"',
        },
    )


@app.get("/api/formulations")
async def list_formulations(
    document_id: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> Dict[str, Any]:
    return store.list_formulations(
        document_id=document_id,
        page=page,
        page_size=page_size,
    )


@app.post("/api/search")
async def search_documents(payload: SearchRequest) -> Dict[str, Any]:
    documents, total = store.search_documents(
        query=payload.query,
        material_type=payload.material_type or "",
        performance_level=payload.performance_level or "",
        date_from=payload.date_from or "",
        date_to=payload.date_to or "",
        page=payload.page,
        page_size=payload.page_size,
    )
    sanitized = [
        {
            key: value
            for key, value in document.items()
            if key not in {"full_text", "chunks", "citations"}
        }
        for document in documents
    ]
    return {
        "documents": sanitized,
        "total": total,
        "page": payload.page,
        "page_size": payload.page_size,
    }


@app.post("/api/retrieve")
async def retrieve(payload: RetrieveRequest) -> Dict[str, Any]:
    return store.retrieve(
        query=payload.query,
        top_k=payload.top_k,
        filters=payload.filters or {},
    )


@app.post("/api/chat")
async def chat(payload: ChatRequest) -> Dict[str, Any]:
    return store.chat(
        query=payload.query,
        context=payload.context or "",
        use_history=payload.use_history,
        session_id=payload.session_id,
        reasoning_enabled=payload.reasoning_enabled,
    )


@app.post("/api/chat/stream")
async def chat_stream(payload: ChatRequest) -> StreamingResponse:
    history = store.load_chat_history(session_id=payload.session_id) if payload.use_history else []

    def event_stream():
        final_response: Optional[Dict[str, Any]] = None
        saved_session_id: Optional[str] = payload.session_id
        try:
            for event in run_chat_graph_stream(
                store,
                query=payload.query,
                context=payload.context or "",
                history=history,
                reasoning_enabled=payload.reasoning_enabled,
            ):
                if event.get("type") == "final":
                    final_response = event.get("response") or {}
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as exc:
            final_response = {
                "content": f"发生错误: {str(exc)}",
                "status": "error",
                "source_documents": [],
            }
            yield f"data: {json.dumps({'type': 'final', 'response': final_response}, ensure_ascii=False)}\n\n"
        finally:
            if payload.use_history and final_response and final_response.get("content"):
                updated = history + [
                    {"role": "user", "content": payload.query},
                    {
                        "role": "assistant",
                        "content": str(final_response.get("content") or ""),
                        "source_documents": final_response.get("source_documents", []),
                        "agent_plan": final_response.get("agent_plan", {}),
                    },
                ]
                saved_session_id = store.save_chat_history(updated, session_id=payload.session_id)
                final_response["session_id"] = saved_session_id

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.get("/api/chat/sessions")
async def list_chat_sessions() -> Dict[str, Any]:
    return {"sessions": store.list_chat_sessions()}


@app.get("/api/chat/sessions/{session_id}")
async def get_chat_session(session_id: str) -> Dict[str, Any]:
    session = store.get_chat_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return session


@app.get("/api/stats")
async def get_stats() -> Dict[str, int]:
    return store.get_stats()


@app.post("/api/clear_history")
async def clear_history(session_id: Optional[str] = Query(default=None)) -> Dict[str, str]:
    store.clear_chat_history(session_id=session_id)
    return {"status": "success"}


@app.post("/api/clear_library")
async def clear_library() -> Dict[str, Any]:
    result = store.clear_library()
    return {"status": "success", **result}

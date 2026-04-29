# Current Architecture

## What the project is now

This repository is now a local battery-electrolyte literature assistant centered on structured electrolyte records rather than raw PDF chunk storage.

The active flow is:

1. Upload a public PDF.
2. Extract and clean the main body text.
3. Build document-level and electrolyte-level structured records.
4. Persist those records in `data/app_runtime/documents.json`.
5. Use local retrieval over structured electrolyte records.
6. Use `LangGraph` to decide whether chat should use retrieval, memory, or direct answering.

## Active backend modules

- `backend/main.py`
  FastAPI app and business endpoints.
- `backend/app_state.py`
  Runtime store, upload flow, indexing, settings, retrieval, and chat history.
- `backend/chat_graph.py`
  Planner and execution graph for chat.
- `backend/pdf_processor.py`
  PDF parsing and body-text cleaning.
- `backend/data_extractor.py`
  Local extraction helpers used as part of the indexing pipeline.

## Active frontend routes

- `/`
- `/upload`
- `/search`
- `/chat`
- `/formulations`
- `/document/:id`

## Storage model

- `data/app_runtime/uploads/`
  Raw uploaded PDFs.
- `data/app_runtime/documents.json`
  Structured document and electrolyte records.
- `data/app_runtime/chat_history.json`
  Conversation history.
- `data/app_runtime/settings.json`
  Runtime settings such as analysis mode.

## Chat agent design

The chat system uses three tool descriptions:

- `rag_search`
  For evidence-grounded battery-electrolyte questions.
- `conversation_memory`
  For follow-up questions that depend on prior turns.
- `direct_answer`
  For capability questions, meta discussion, or non-retrieval answers.

The planner returns:

- `selected_tools`
- `reason`
- `answer_strategy`
- `needs_retrieval`
- `query_rewrite`

## Removed legacy design

The repository no longer uses the earlier planned stack of:

- PostgreSQL
- Milvus
- Redis
- Celery
- old vector chunk storage modules

Those files and reports were removed to keep the repository aligned with the current implementation.

# 电解智 / electrolight

电解智是一个面向电池电解质研究的文献智能体系统。它支持上传公开 PDF 文献，清洗正文后调用 DeepSeek 做全文结构化分析，并基于结构化知识库提供文献浏览、搜索、问答和 PDF 预览能力。

electrolight is an AI research agent for battery electrolyte literature. It ingests public PDF papers, cleans the full text, uses DeepSeek for structured analysis, and provides a literature library, search, chat, and PDF preview on top of a structured knowledge base.

## 核心能力 / Core Features

- 上传公开 PDF 文献并按 DOI 去重  
  Upload public PDF papers with DOI-based deduplication
- 清洗正文后调用 DeepSeek 做全文结构化分析  
  Clean paper text and run full-text structured analysis with DeepSeek
- 生成三层知识结构  
  Build a three-layer knowledge structure
  - 文献级摘要与评价 / Paper summaries and evaluations
  - 电解质记录与性能 / Electrolyte records and performance
  - 章节级总结 / Section-level summaries
- 文献库浏览、文献详情和 PDF 预览  
  Literature library, document details, and PDF preview
- 基于 LangGraph 的问答 Agent  
  LangGraph-based chat agent
- DeepSeek V4 Flash / Pro 切换  
  DeepSeek V4 Flash / Pro switching
- 问答推理模式开关  
  Chat reasoning mode toggle
- 中英文界面切换  
  Chinese / English UI switching

## 当前架构 / Current Architecture

系统当前采用“先理解、后检索”的结构，而不是直接对 PDF 原文做大规模普通分片。

The system follows a “understand first, retrieve later” design instead of raw large-scale PDF chunking.

主要链路 / Main pipeline:

1. 上传 PDF  
   Upload PDF
2. 清洗正文、去掉大量非研究正文噪声  
   Clean text and remove non-body noise
3. 调用 DeepSeek 输出结构化结果  
   Use DeepSeek to produce structured outputs
4. 入库为文献摘要、电解质记录、章节总结  
   Store paper summaries, electrolyte records, and section summaries
5. 问答时由 LangGraph 规划工具、检索路径和答案综合  
   Let LangGraph plan tools, retrieval paths, and answer synthesis

更多说明见 / For more details:

- [docs/CURRENT_ARCHITECTURE.md](docs/CURRENT_ARCHITECTURE.md)

## 技术栈 / Tech Stack

### 后端 / Backend

- FastAPI
- LangGraph
- Requests
- 本地 JSON 运行时存储 / Local JSON runtime storage

关键文件 / Key files:

- `backend/main.py`
- `backend/app_state.py`
- `backend/chat_graph.py`
- `backend/pdf_processor.py`

### 前端 / Frontend

- React
- TypeScript
- Vite
- Zustand

关键目录 / Key paths:

- `frontend/src/components/pages/`
- `frontend/src/components/features/`
- `frontend/src/store/appStore.ts`
- `frontend/src/services/api.ts`

## 主要页面 / Main Pages

- `/`  
  首页 / Home
- `/upload`  
  上传文献 / Upload
- `/formulations`  
  文献库 / Literature Library
- `/search`  
  搜索 / Search
- `/chat`  
  问答 / Chat
- `/settings`  
  设置 / Settings
- `/help`  
  帮助 / Help

## 主要 API / Main API Endpoints

- `POST /api/upload`
- `GET /api/documents`
- `GET /api/documents/{id}`
- `DELETE /api/documents/{id}`
- `GET /api/documents/{id}/pdf`
- `GET /api/formulations`
- `POST /api/search`
- `POST /api/retrieve`
- `POST /api/chat`
- `POST /api/chat/stream`
- `GET /api/chat/sessions`
- `GET /api/settings`
- `POST /api/settings`
- `POST /api/settings/deepseek_api_key`
- `DELETE /api/settings/deepseek_api_key`
- `POST /api/clear_library`
- `POST /api/clear_history`

## 快速开始 / Quick Start

### 1. 创建虚拟环境 / Create a Python virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. 配置环境变量 / Configure environment variables

复制 `.env.example` 为 `.env`，至少填写以下内容：

Copy `.env.example` to `.env` and fill in at least:

```env
DEEPSEEK_API_KEY=your_api_key_here
DEEPSEEK_MODEL=deepseek-v4-flash
DEEPSEEK_BASE_URL=https://api.deepseek.com
```

如需覆盖前端默认 API 地址，可在 `frontend/.env` 中设置：

If you want to override the default frontend API address, set this in `frontend/.env`:

```env
VITE_API_URL=http://127.0.0.1:8001/api
```

### 3. 启动后端 / Start the backend

```powershell
.\.venv\Scripts\python -m uvicorn backend.main:app --reload --port 8001
```

后端文档 / Backend docs:

- `http://127.0.0.1:8001/docs`

### 4. 启动前端 / Start the frontend

```powershell
cd frontend
npm install
npm run dev
```

前端入口 / Frontend entry:

- `http://127.0.0.1:5173/`

## 发布与上传建议 / Release and Upload Notes

### 不建议提交到 GitHub 的内容 / Do not upload these to GitHub

- `.env`
- `frontend/.env`
- `.venv/`
- `frontend/node_modules/`
- `frontend/dist/`
- `data/app_runtime/`
- `code_chat/`
- 本地 PDF、聊天记录、预览副本  
  Local PDFs, chat history, and preview copies

### 当前仓库检查结果 / Current Repository Check Summary

- 已扫描可分享文件，未发现应公开文件中的明文真实 API Key  
  Shareable files were scanned and no real plaintext API keys were found in files that should be published
- `.env.example` 中仅包含占位符 `your_api_key_here`，这属于正常示例内容  
  `.env.example` only contains the placeholder `your_api_key_here`, which is expected
- `.gitignore` 已覆盖常见本地文件、构建产物、运行时数据和密钥文件  
  `.gitignore` already covers common local files, build artifacts, runtime data, and secret files
- 根目录当前尚未形成正式提交历史，上传前建议先本地执行一次 `git status` 再确认  
  The project is not yet in a clean committed state; run `git status` before publishing

### 上传前最后检查 / Final Checklist Before Upload

1. 确认 `.env` 和 `frontend/.env` 没有被加入版本控制  
   Make sure `.env` and `frontend/.env` are not tracked
2. 确认 `data/app_runtime/` 中没有想保留的私人数据  
   Make sure `data/app_runtime/` does not contain private data you want to keep local
3. 本地启动一次前后端并验证主链路  
   Start backend and frontend locally and verify the main flow
4. 检查上传、文献库、PDF 预览、问答、设置页面是否正常  
   Verify upload, library, PDF preview, chat, and settings
5. 再执行一次 `git status` 和 `git diff --stat`  
   Run `git status` and `git diff --stat` one last time

## 项目定位 / Project Scope

这个项目当前是一个垂直场景研究工具，重点服务于电池电解质文献理解与问答，不是通用材料平台。

This project is currently a vertical research tool focused on battery electrolyte literature understanding and QA, not yet a general-purpose materials platform.

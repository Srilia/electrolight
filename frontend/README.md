# 前端说明

前端基于 `React + TypeScript + Vite + Zustand`，用于承载电解智的文献库、搜索、问答、上传、设置与帮助页面。

## 主要页面

- `/`
- `/upload`
- `/formulations`
- `/search`
- `/chat`
- `/settings`
- `/help`
- `/document/:id`

## 启动方式

```powershell
cd frontend
npm install
npm run dev
```

默认开发地址：

- `http://127.0.0.1:5173/`

## 后端地址

当前推荐通过 `frontend/.env` 指定后端 API 地址：

```env
VITE_API_URL=http://127.0.0.1:8001/api
```

如果未显式配置，前端会使用代码中的默认 API 地址。

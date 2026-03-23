# Frontend Dashboard

Next.js 15 + TypeScript 前端仪表盘，用于查看后端 `/api/stats`、`/api/articles`、`/api/demands` 和 `/api/reports/{date}`。

## 启动

```bash
cd frontend
npm install
npm run dev
```

默认读取后端地址 `http://localhost:8000`。如果后端不在本机或端口不同，设置：

```bash
export NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000
```

## 配套后端

先启动后端：

```bash
source .venv/bin/activate
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

## 说明

- 页面需要后端 API 可用，否则只会显示错误态。
- 当前只做仪表盘骨架和数据展示，不包含写操作。
- Reddit 采集依赖 OAuth 凭证，未配置时会跳过并提示。

# 基于 Dify 的智能检索 Agent 系统：项目功能与 Demo 运行指南

## 1. 项目定位

当前仓库并不只是“技术方案文档”，而是一个**已经具备本地可运行 Demo 能力**的混合 RAG 项目。它以 Dify 为后续编排平台，当前代码重点实现了三部分：

- `my-app/`：Next.js 前端聊天界面
- `Backend/`：FastAPI 自定义检索服务
- `docker-compose.yml`：本地 Qdrant 向量库

当前最容易跑通的链路是：

```text
浏览器页面（3000）
  -> Frontend API Proxy /api/retrieval
  -> Backend /api/retrieval
  -> Qdrant 向量检索（6333）
```

也就是说，**本地 Demo 可以先不依赖完整 Dify 配置直接跑通**；Dify 更适合作为下一阶段接入真实工作流、聊天编排和知识库节点时使用。

---

## 2. 当前项目已经包含的功能

### 2.1 前端能力（`my-app/`）

根据 `my-app/app/page.tsx`、`my-app/app/components/`、`my-app/app/api/` 和 `my-app/service/`，当前前端已经具备：

1. **聊天式 Web UI**
   - 基于 Next.js 14 App Router
   - 含主聊天界面、侧边栏、配置场景和基础 UI 组件

2. **前端代理层**
   - `my-app/app/api/retrieval/route.ts` 会把请求转发到 `BACKEND_URL/api/retrieval`
   - 这样前端无需直接暴露后端地址给浏览器逻辑

3. **Dify 预留接入能力**
   - `.env.example` 中已预留：
     - `DIFY_API_URL`
     - `DIFY_API_KEY`
     - `NEXT_PUBLIC_APP_ID`
     - `NEXT_PUBLIC_APP_KEY`
     - `NEXT_PUBLIC_API_URL`
   - 说明该前端既支持当前本地检索代理，也为后续 Dify Chatflow / Workflow 接入留好了入口

4. **国际化与现代前端栈**
   - i18n 多语言
   - Tailwind CSS
   - TypeScript
   - `dify-client` 依赖已安装在 `package.json`

### 2.2 后端能力（`Backend/`）

根据 `Backend/app/main.py`、`Backend/app/api/routes.py`、`Backend/app/config.py`、`Backend/README.md` 以及相关测试文件，当前后端已经实现：

1. **FastAPI 服务入口**
   - `GET /health`
   - `POST /api/retrieval`

2. **Dify 外部知识检索接口风格的数据返回**
   - 返回结构为：

```json
{
  "records": [
    {
      "content": "...",
      "title": "...",
      "score": 0.95,
      "metadata": {}
    }
  ]
}
```

3. **Qdrant 向量检索集成**
   - `QDRANT_URL`、`QDRANT_COLLECTION_NAME` 等均已配置化
   - 支持本地 Qdrant HTTP / gRPC 连接

4. **本地 embedding 能力**
   - 默认使用本地 `Qwen3-Embedding-0.6B`
   - 由 `QWEN_EMBEDDING_MODEL_DIR` 指向模型目录

5. **文档导入（ingestion）能力**
   - `Backend/scripts/ingest_local_documents.py`
   - 可把本地 `.md` / `.txt` 批量切块后写入 Qdrant

6. **智能切块能力**
   - 结构感知切块（Markdown / Text）
   - token 感知切块
   - 保留 chunk overlap

7. **混合检索能力**
   - Dense route：向量检索
   - Lexical route：词法检索
   - RRF 融合：`RETRIEVAL_ENABLE_RRF=true`

8. **上下文扩展能力**
   - `RETRIEVAL_EXPAND_ADJACENT=true`
   - 能把命中 chunk 的邻接 chunk 一起补回来，提升上下文完整性

9. **Fallback 检索能力**
   - 即使 Qdrant 不可用或为空，也保留了 fallback 路径，便于本地开发阶段调试

10. **测试覆盖**
   - `Backend/tests/test_qdrant_qwen_e2e.py`
   - 校验真实 ingest -> Qdrant -> `/api/retrieval` 的闭环
   - 还覆盖 metadata filter、top_k 等检索行为

### 2.3 脚本与运维能力（`scripts/`）

根目录下已提供一套比较完整的 Windows PowerShell 启动与验证脚本：

- `scripts/start-qdrant.ps1`：启动 Qdrant
- `scripts/start-backend.ps1`：启动 FastAPI
- `scripts/start-frontend.ps1`：启动 Next.js
- `scripts/start-all.ps1`：一键按依赖顺序启动全部服务
- `scripts/quick-start.ps1`：快速后台启动
- `scripts/smoke-test.ps1`：验证本地链路
- `scripts/retrieval-e2e-test.ps1`：更完整的 E2E 检查

其中 `start-all.ps1` 已内置：

- Docker 可用性检查
- Backend 虚拟环境检查
- Frontend `node_modules` 检查
- 端口冲突提示
- Qdrant / Backend 健康等待

这说明当前仓库已经很接近“开箱跑 demo”的状态。

---

## 3. 本地 Demo 能跑到什么程度

### 可以直接跑通的部分

在**不配置真实 Dify 应用**的情况下，你可以先跑通：

1. Qdrant 启动
2. FastAPI 检索服务启动
3. Next.js 前端启动
4. 通过 `smoke-test.ps1` 验证
5. 手动调用前端 `/api/retrieval`
6. 如果本地准备好 embedding 模型和样本文档，还可以做真实向量检索演示

### 暂时不一定直接跑通的部分

以下能力需要你补充外部环境后再启用：

1. **完整 Dify Chatflow / Workflow 联调**
2. **真实 Dify App ID / API Key 的聊天对接**
3. **LLM 供应商密钥配置**
4. **完整的 Dify 外部知识库节点回调联调**

---

## 4. 运行 Demo 前需要准备什么

## 4.1 基础环境

建议准备：

- **Windows + PowerShell**（当前脚本以 PowerShell 为主）
- **Docker Desktop**（必须，用于 Qdrant；后续也可用于 Dify）
- **Python 3.10+**
- **Node.js 18+**

建议确保以下端口未被占用：

- `3000`：前端
- `8000`：后端
- `6333`：Qdrant HTTP
- `6334`：Qdrant gRPC
- `80`：若后续要启动 Dify Web
- `5001`：若后续要启动 Dify API

## 4.2 模型与数据准备

如果你想演示**真实向量检索**，还需要：

1. 在 `Backend/models/Qwen3-Embedding-0.6B` 准备好本地 embedding 模型
2. 准备一批本地 `.md` 或 `.txt` 文档
3. 使用 ingestion 脚本把文档写入 Qdrant

如果你只是先验证系统是否能启动、接口是否通畅，则可以先不做真实入库，先跑 smoke test。

---

## 5. 如何配置当前环境来跑一个 Demo

下面按“最小可运行 demo”给出推荐顺序。

### 第 1 步：启动 Qdrant

在项目根目录执行：

```powershell
./scripts/start-qdrant.ps1
```

或者手动执行：

```powershell
docker compose up -d qdrant
```

验证：

- `http://localhost:6333/healthz`

### 第 2 步：配置并安装后端

进入 `Backend/`：

```powershell
cd Backend
./scripts/setup_venv.ps1
Copy-Item .env.example .env
```

默认关键配置如下（通常先不用改）：

```env
QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION_NAME=documents
QWEN_EMBEDDING_MODEL_DIR=./models/Qwen3-Embedding-0.6B
RETRIEVAL_ENABLE_MULTI_ROUTE=true
RETRIEVAL_ENABLE_RRF=true
RETRIEVAL_EXPAND_ADJACENT=true
```

如果你暂时**不接 Dify**，可以保持：

```env
DIFY_EXTERNAL_API_KEY=
```

返回项目根目录后启动后端：

```powershell
cd ..
./scripts/start-backend.ps1
```

验证：

- `http://localhost:8000/health`

### 第 3 步：配置并安装前端

进入 `my-app/`：

```powershell
cd my-app
npm install
Copy-Item .env.example .env.local
```

最小本地 demo 建议至少确认：

```env
BACKEND_URL=http://localhost:8000
RETRIEVAL_TOP_K=5
RETRIEVAL_SCORE_THRESHOLD=0
```

如果当前只是先跑本地代理链路，下面这些 Dify 变量可以暂时留空：

```env
NEXT_PUBLIC_APP_ID=
NEXT_PUBLIC_APP_KEY=
NEXT_PUBLIC_API_URL=
DIFY_API_KEY=
DIFY_API_URL=https://api.dify.ai/v1
```

启动前端：

```powershell
npm run dev
```

或者回到根目录直接执行：

```powershell
cd ..
./scripts/start-frontend.ps1
```

验证：

- 打开 `http://localhost:3000`

### 第 4 步：运行系统级 smoke test

在根目录执行：

```powershell
./scripts/smoke-test.ps1
```

这个脚本会检查四件事：

1. Qdrant 是否可访问
2. Backend `/health` 是否可访问
3. Backend `/api/retrieval` 是否可访问
4. Frontend `/api/retrieval` 代理是否可访问

只要这一步通过，说明**本地 demo 主链路已经打通**。

---

## 6. 如果要演示“真实检索效果”，还需要再做什么

### 第 1 步：准备本地 embedding 模型

根据 `Backend/.env.example` 和测试文件，后端默认期待模型位于：

```text
Backend/models/Qwen3-Embedding-0.6B
```

如果该目录不存在，真实向量检索与 Qdrant E2E 测试通常无法完成。

### 第 2 步：准备样本文档

你可以使用：

- `Backend/sample_docs/`
- 或者你自己准备的 `.md` / `.txt` 文档目录

### 第 3 步：执行入库

示例：

```powershell
cd Backend
& ".\.venv\Scripts\python.exe" .\scripts\ingest_local_documents.py .\sample_docs
```

如果只想先预览，不真正写入：

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\ingest_local_documents.py .\sample_docs --dry-run
```

### 第 4 步：再次做检索验证

可以重新运行：

```powershell
cd ..
./scripts/smoke-test.ps1
```

或者直接 POST 到：

```text
http://localhost:8000/api/retrieval
```

---

## 7. 一键启动方式

如果你已经提前完成：

- `Backend/.venv` 已创建
- `my-app/node_modules` 已安装
- Docker Desktop 已启动

那么可以直接在根目录执行：

```powershell
./scripts/start-all.ps1
```

它会按顺序：

1. 启动 Qdrant
2. 等待 Qdrant 健康
3. 启动 Backend
4. 等待 Backend 健康
5. 启动 Frontend

这也是当前仓库最适合演示给老师、同学或答辩现场使用的启动方式。

---

## 8. 后续接入 Dify 时需要注意什么

这里有一个很关键的点：

### 8.1 当前本地代码路径是 `/api/retrieval`

仓库当前真实实现的后端接口是：

```text
POST http://localhost:8000/api/retrieval
```

前端代理也是转发到这个地址。

### 8.2 Dify External Knowledge 官方约定通常是 `/retrieval`

官方文档常见约定是：

```text
POST {base_url}/retrieval
```

所以你后续如果要把这个项目正式挂到 Dify 的 External Knowledge API：

- 要么在后端增加一个 `/retrieval` 兼容路由
- 要么确认 Dify 配置方式能正确指向你的真实接口

### 8.3 鉴权也要同步

如果后端配置了：

```env
DIFY_EXTERNAL_API_KEY=your-key
```

那么 Dify 侧也必须使用同一个 Bearer Token，否则会返回 `401`。

---

## 9. 推荐的 Demo 演示方案

如果你的目标是“先把项目演示跑起来”，推荐下面这条路线：

### 方案 A：最稳妥的本地 demo

1. 启动 Qdrant
2. 启动 Backend
3. 启动 Frontend
4. 跑 `smoke-test.ps1`
5. 打开 `http://localhost:3000`
6. 展示前端页面、后端接口和向量库服务都在运行

这个方案的优点是：

- 不依赖完整 Dify 部署
- 成本最低
- 最容易快速成功

### 方案 B：增强版检索 demo

在方案 A 基础上，再补：

1. 下载本地 Qwen embedding 模型
2. 执行文档 ingest
3. 展示真实向量检索结果
4. 展示 metadata filter、top_k、RRF 等检索能力

### 方案 C：完整 Dify 联动 demo

在前两步都稳定后，再补：

1. 本地部署 Dify
2. 配置 Dify App / Workflow
3. 在 Dify 的知识检索节点中接入当前自定义检索服务
4. 让 Dify 负责大模型编排，当前 Backend 负责外部知识检索

---

## 10. 一份最小可执行清单

如果你只想照着做，按这个顺序即可：

```powershell
# 1) 启动 Qdrant
./scripts/start-qdrant.ps1

# 2) 初始化后端（首次）
cd Backend
./scripts/setup_venv.ps1
Copy-Item .env.example .env
cd ..

# 3) 安装前端依赖（首次）
cd my-app
npm install
Copy-Item .env.example .env.local
cd ..

# 4) 启动后端
./scripts/start-backend.ps1

# 5) 启动前端
./scripts/start-frontend.ps1

# 6) 验证主链路
./scripts/smoke-test.ps1
```

成功后访问：

- 前端：`http://localhost:3000`
- 后端健康检查：`http://localhost:8000/health`
- Qdrant：`http://localhost:6333/healthz`

---

## 11. 结论

从当前仓库代码来看，这个项目已经具备一个**本地可演示的智能检索 Agent 原型系统**，而不只是停留在方案设计阶段。

它已经实现了：

- 前端聊天界面
- 后端检索 API
- Qdrant 向量检索
- 本地 embedding 接入
- 文档入库流程
- 混合检索与 RRF 融合
- 上下文扩展
- 自动化 smoke test

如果你的目标是“先跑一个 demo”，最推荐的路径是：

> **先跑本地 Frontend + Backend + Qdrant 三件套，再决定是否把 Dify 作为第二阶段集成。**

这样成功率最高，也最符合当前代码库的真实完成状态。

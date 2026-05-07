# Dify二次开发技术实现方案（本地部署版）

## 概述

本文档详细阐述基于Dify平台进行非侵入式系统级二次开发的技术方案，项目题目为基于Dify的智能检索Agent系统，方案采用**混合架构+ 本地部署**，核心思路是：

- **前端自建**：Next.js本地运行（localhost:3000）
- **检索自定义**：通过External Knowledge API实现自定义检索算法
- **核心能力复用**：LLM调用与工作流编排由本地Dify提供（Docker部署）
- **完全本地**：所有服务均在本地运行，数据不出本机

---

## 一、架构设计

### 1.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        本地开发环境（Docker Compose）                          │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      Next.js Frontend (localhost:3000)                │    │
│  │  ├── 聊天界面组件                                                     │    │
│  │  ├── 知识库管理页面                                                   │    │
│  │  └── API Routes (代理层)                                              │    │
│  │                                                                       │    │
│  │  npm run dev / npm run build && npm start                             │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                      │                                      │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │   RAG Service (localhost:8000)              │    │
│  │   • 实现 /retrieval API端点 ✓              │    │
│  │   • 向量检索逻辑 ✓                          │    │
│  │   • RRF融合 [可选]                         │    │
│  │   • 上下文感知检索 [可选]                   │    │
│  │                                                                       │    │
│  │   uvicorn main:app --reload --port 8000                              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                      │                                      │
│                                      ▼                                      │
│  ┌─────────────────────┐    ┌─────────────────────────────────────────┐    │
│  │   Qdrant (本地)      │    │   Dify (Docker Compose)                │    │
│  │   localhost:6333    │    │   • Web: localhost:80                   │    │
│  │   (向量数据库)        │    │   • API: localhost:5001                │    │
│  │                      │    │   • PostgreSQL + Redis + Weaviate      │    │
│  │   或 Weaviate本地     │    │   • External Knowledge API ✓           │    │
│  │                      │    │   • Workflow Orchestration ✓           │    │
│  └─────────────────────┘    └─────────────────────────────────────────┘    │
│                                                                             │
│  【🔴 必须实现】  【🟡 可选实现】  【🟢 使用Dify或自建】  【🔵 使用Dify】      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 1.2 核心数据流

```
用户查询
    │
    ▼
┌─────────────────────────────────────┐
│  Next.js Frontend (localhost:3000)  │
│  1. 接收用户输入                      │
│  2. 调用 API Routes                  │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Dify Workflow (Chatflow)           │        │
│  3. Knowledge Retrieval 节点         │
│     调用 External Knowledge API      │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  RAG Service (localhost:8000)        │
│  4. 执行自定义检索算法                 │
│  5. 返回 {records: [...]}            │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Dify Workflow (继续执行)            │
│  6. LLM 节点生成回答                  │
│  7. 返回结果给用户                    │
└─────────────────────────────────────┘
```

---

## 二、功能分工矩阵

### 2.1 实现责任分布

| 功能模块 | 实现方 | 类型标注 | 本地部署说明 |
|---------|--------|---------|-------------|
| **前端界面** | 自建 | 🔴 必须实现 | Next.js本地运行 |
| **API代理层** | 自建 | 🔴 必须实现 | Next.js API Routes |
| **聊天界面** | 自建 | 🔴 必须实现 | React组件 |
| **/retrieval API** | 自建 | 🔴 必须实现 | FastAPI本地运行 |
| **向量检索** | 自建 | 🔴 必须实现 | Qdrant/Weaviate本地 |
| **用户认证** | 自建 | 🟡 可选实现 | 本地数据库 |
| **知识库管理** | 自建或Dify | 🟢 二选一 | 推荐使用Dify内置 |
| **工作流编排** | Dify | 🔵 使用Dify | 本地Docker部署 |
| **LLM调用** | Dify | 🔵 使用Dify | 需配置API Key |
| **对话历史** | Dify | 🔵 使用Dify | 本地PostgreSQL |
| **文档上传** | Dify | 🟢 可选Dify | 使用Dify内置 |
| **分块策略** | Dify | 🟢 可选Dify | 使用Dify内置 |
| **Embedding** | Dify | 🟢 可选Dify | 使用Dify内置 |
| **RRF融合** | 自建 | 🟡 可选实现 | 检索算法创新 |
| **上下文感知** | 自建 | 🟡 可选实现 | 高级检索增强 |

**图例说明：**
- 🔴 必须实现：项目核心功能，必须有自己编码
- 🟡 可选实现：增强功能，可按需实现
- 🟢 二选一/可选Dify：可使用Dify内置功能，也可自己实现
- 🔵 使用Dify：完全使用本地Dify服务

### 2.2 使用External Knowledge API时的实现项

| 步骤 | 实现方 | 代码位置 | 说明 |
|-----|--------|---------|------|
| 1. 启动本地Dify | Docker | docker-compose.yml | `docker compose up -d` |
| 2. 创建外部知识库 | Dify网页 | localhost:80 | 在知识库设置中选择"External" |
| 3. 配置API端点 | Dify网页 | Knowledge Settings | 填写 `http://host.docker.internal:8000/retrieval` |
| 4. 实现/retrieval | 自建 | rag-service/api/ | 按规范返回records |
| 5. 向量存储管理 | 自建 | rag-service/db/ | 文档向量化和索引 |
| 6. 检索算法 | 自建 | rag-service/retrieval/ | 自定义搜索逻辑 |
| 7. Workflow配置 | Dify网页 | Studio | 添加Knowledge Retrieval节点 |

---

## 三、技术栈选择

### 3.1 前端技术栈

| 技术 | 版本 | 本地运行方式 |
|-----|------|-------------|
| Next.js | 14+ | `npm run dev` 或 `npm run build && npm start` |
| React | 18+ | 随Next.js |
| TypeScript | 5+ | 随Next.js |
| Tailwind CSS | 3+ | 随Next.js |
| TanStack Query | 5+ | `npm install @tanstack/react-query` |
| Zustand | 4+ | `npm install zustand` |

### 3.2 后端技术栈（RAG服务）

| 技术 | 版本 | 本地运行方式 |
|-----|------|-------------|
| Python | 3.10+ | 系统安装或conda |
| FastAPI | 最新 | `uvicorn main:app --reload` |
| Qdrant Client | 最新 | `pip install qdrant-client` |
| Pydantic | 2+ | `pip install pydantic` |

### 3.3 基础设施（Docker Compose）

| 服务 | 镜像 | 端口 | 说明 |
|-----|------|------|------|
| Dify API | langgenius/dify-api | 5001 | 后端服务 |
| Dify Web | langgenius/dify-web | 80 | 前端界面 |
| Dify Worker | langgenius/dify-api | - | 异步任务 |
| PostgreSQL | postgres:15 | 5432 | 数据库 |
| Redis | redis:alpine | 6379 | 缓存 |
| Weaviate | semitechnologies/weaviate | 8080 | 向量数据库（Dify内置） |
| Qdrant | qdrant/qdrant | 6333 | 自建向量数据库 |



---

## 四、Docker Compose完整配置

### 4.1 主配置文件

```yaml
# docker-compose.yml
version: '3.8'

services:
  # ==================== Dify核心服务 ====================
  api:
    image: langgenius/dify-api:latest
    restart: always
    environment:
      - MODE=api
      - LOG_LEVEL=INFO
      - SECRET_KEY=${SECRET_KEY:-your-secret-key-change-in-production}
      - DB_USERNAME=postgres
      - DB_PASSWORD=${DB_PASSWORD:-difyai123456}
      - DB_HOST=db
      - DB_PORT=5432
      - DB_DATABASE=dify
      - REDIS_HOST=redis
      - REDIS_PORT=6379
      - REDIS_DB=0
      - CELERY_BROKER_URL=redis://redis:6379/0
      - WEAVIATE_ENDPOINT=http://weaviate:8080
      # 外部知识库API配置
      - EXTERNAL_KNOWLEDGE_API_ENABLED=true
    depends_on:
      - db
      - redis
      - weaviate
    ports:
      - "5001:5001"
    volumes:
      - ./dify/storage:/app/storage
    networks:
      - dify-network

  worker:
    image: langgenius/dify-api:latest
    restart: always
    environment:
      - MODE=worker
      - LOG_LEVEL=INFO
      - SECRET_KEY=${SECRET_KEY:-your-secret-key-change-in-production}
      - DB_USERNAME=postgres
      - DB_PASSWORD=${DB_PASSWORD:-difyai123456}
      - DB_HOST=db
      - DB_PORT=5432
      - DB_DATABASE=dify
      - REDIS_HOST=redis
      - REDIS_PORT=6379
      - REDIS_DB=0
      - CELERY_BROKER_URL=redis://redis:6379/0
      - WEAVIATE_ENDPOINT=http://weaviate:8080
    depends_on:
      - db
      - redis
      - weaviate
    volumes:
      - ./dify/storage:/app/storage
    networks:
      - dify-network

  web:
    image: langgenius/dify-web:latest
    restart: always
    environment:
      - CONSOLE_API_URL=http://api:5001
      - APP_API_URL=http://api:5001
    ports:
      - "80:3000"
    depends_on:
      - api
    networks:
      - dify-network

  db:
    image: postgres:15-alpine
    restart: always
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: ${DB_PASSWORD:-difyai123456}
      POSTGRES_DB: dify
    volumes:
      - ./dify/db:/var/lib/postgresql/data
    networks:
      - dify-network

  redis:
    image: redis:alpine
    restart: always
    volumes:
      - ./dify/redis:/data
    networks:
      - dify-network

  weaviate:
    image: semitechnologies/weaviate:latest
    restart: always
    environment:
      - QUERY_DEFAULTS_LIMIT=25
      - AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED=true
      - PERSISTENCE_DATA_PATH=/var/lib/weaviate
    volumes:
      - ./dify/weaviate:/var/lib/weaviate
    networks:
      - dify-network

  # ==================== 自建RAG服务 ====================
  rag-service:
    build:
      context: ./rag-service
      dockerfile: Dockerfile
    restart: always
    environment:
      - DIFY_API_KEY=${DIFY_API_KEY:-}
      - QDRANT_URL=http://qdrant:6333
      - QDRANT_API_KEY=${QDRANT_API_KEY:-}
    ports:
      - "8000:8000"
    depends_on:
      - qdrant
    networks:
      - dify-network
    extra_hosts:
      - "host.docker.internal:host-gateway"

  qdrant:
    image: qdrant/qdrant:latest
    restart: always
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - ./qdrant_storage:/qdrant/storage
    networks:
      - dify-network

networks:
  dify-network:
    driver: bridge
```

### 4.2 RAG服务配置

```dockerfile
# rag-service/Dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```txt
# rag-service/requirements.txt
fastapi>=0.100.0
uvicorn>=0.23.0
qdrant-client>=1.4.0
pydantic>=2.0.0
python-dotenv>=1.0.0
httpx>=0.24.0
```

---

## 五、External Knowledge API规范

### 5.1 API端点

本地RAG服务需要实现：

```
POST http://host.docker.internal:8000/retrieval
Content-Type: application/json
Authorization: Bearer {your_api_key}
```

### 5.2 请求格式

```json
{
  "query": "用户查询文本",
  "knowledge_id": "知识库ID（用于多知识库场景）",
  "retrieval_setting": {
    "top_k": 10,
    "score_threshold": 0.5
  },
  "metadata_condition": {
    "filter": {
      "category": "technical_docs",
      "version": {"$gte": "2.0"}
    }
  }
}
```

### 5.3 响应格式（必须遵守）

```json
{
  "records": [
    {
      "content": "检索到的文档内容",
      "title": "文档标题",
      "score": 0.95,
      "metadata": {
        "source": "https://example.com/doc1",
        "category": "technical_docs",
        "updated_at": "2024-01-15"
      }
    }
  ]
}
```

---

## 六、实现步骤详解

### 6.1 Phase 1: 环境准备（第1-2周）

```bash
# 1. 克隆Dify仓库
git clone https://github.com/langgenius/dify.git
cd dify/docker

# 2. 复制环境变量配置
cp .env.example .env
# 编辑 .env 设置密钥

# 3. 启动Dify服务
docker compose up -d

# 4. 验证服务状态
docker compose ps
# 应看到: api, worker, web, db, redis, weaviate 全部 running

# 5. 访问Dify本地
# 打开浏览器: http://localhost
# 创建管理员账号并登录
```

### 6.2 Phase 2: RAG服务开发（第3-4周）

```bash
# 1. 创建项目结构
mkdir -p rag-service/api rag-service/retrieval rag-service/db
cd rag-service

# 2. 创建FastAPI应用
cat > main.py << 'EOF'
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from typing import Optional, List
import os

app = FastAPI(title="RAG Retrieval Service")

class RetrievalRequest(BaseModel):
    query: str
    knowledge_id: Optional[str] = None
    retrieval_setting: dict
    metadata_condition: Optional[dict] = None

class Record(BaseModel):
    content: str
    title: str
    score: float
    metadata: Optional[dict] = None

class RetrievalResponse(BaseModel):
    records: List[Record]

@app.post("/retrieval", response_model=RetrievalResponse)
async def retrieval(
    request: RetrievalRequest,
    authorization: str = Header(None)
):
    # 验证API密钥（可选）
    expected_key = os.getenv("DIFY_API_KEY", "")
    if expected_key and authorization:
        token = authorization.replace("Bearer ", "")
        if token != expected_key:
            raise HTTPException(401, "Invalid API key")
    
    # 执行向量检索
    top_k = request.retrieval_setting.get("top_k", 10)
    score_threshold = request.retrieval_setting.get("score_threshold", 0.5)
    
    results = await search_vectors(
        query=request.query,
        top_k=top_k,
        score_threshold=score_threshold
    )
    
    return RetrievalResponse(records=results)

async def search_vectors(query: str, top_k: int, score_threshold: float):
    """实现向量检索核心逻辑"""
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams, PointStruct
    import uuid
    
    # 连接Qdrant
    client = QdrantClient(
        url=os.getenv("QDRANT_URL", "http://localhost:6333"),
        api_key=os.getenv("QDRANT_API_KEY")
    )
    
    # TODO: 实现实际的检索逻辑
    # 1. 对query进行embedding
    # 2. 在Qdrant中进行向量搜索
    # 3. 过滤低分结果
    # 4. 返回格式化结果
    
    return []

@app.get("/health")
async def health():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
EOF

# 3. 创建依赖文件
cat > requirements.txt << 'EOF'
fastapi>=0.100.0
uvicorn>=0.23.0
qdrant-client>=1.4.0
pydantic>=2.0.0
python-dotenv>=1.0.0
EOF

# 4. 测试服务
uvicorn main:app --reload --port 8000
```

### 6.3 Phase 3: Dify配置（第5周）

```markdown
1. 登录本地Dify
   - 打开 http://localhost
   - 使用管理员账号登录

2. 配置LLM模型
   - 进入"设置 -> 模型供应商"
   - 配置智谱AI、DeepSeek或OpenAI API Key
   - 测试连接确保可用

3. 创建外部知识库
   - 进入"知识库"页面
   - 点击"创建知识库"
   - 选择"外部知识库"
   - 填写配置：
     - 名称：我的检索服务
     - API端点：http://host.docker.internal:8000/retrieval
     - API密钥：（可选）设置的密钥

4. 创建工作流
   - 进入"工作室"
   - 创建新的Chatflow
   - 添加节点：
     - Start节点：接收用户输入
     - Knowledge Retrieval节点：选择外部知识库
     - LLM节点：配置模型和提示词
     - Answer节点：输出结果
   - 连接节点形成流程图

5. 发布应用
   - 点击"发布"按钮
   - 获取API Key用于前端调用
```

### 6.4 Phase 4: 前端开发（第6-7周）

```bash
# 1. 创建Next.js项目
npx create-next-app@latest frontend \
  --typescript \
  --tailwind \
  --app \
  --src-dir

# 2. 安装依赖
cd frontend
npm install @tanstack/react-query zustand

# 3. 配置环境变量
cat > .env.local << 'EOF'
NEXT_PUBLIC_DIFY_API_URL=http://localhost:5001
DIFY_API_KEY=your-api-key-from-dify
EOF

# 4. 创建API代理
cat > src/app/api/chat/route.ts << 'EOF'
import { NextRequest, NextResponse } from 'next/server';

const DIFY_API_URL = process.env.DIFY_API_URL || 'http://localhost:5001';
const DIFY_API_KEY = process.env.DIFY_API_KEY!;

export async function POST(request: NextRequest) {
  const body = await request.json();

  const response = await fetch(`${DIFY_API_URL}/v1/chat-messages`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${DIFY_API_KEY}`,
    },
    body: JSON.stringify({
      query: body.query,
      conversation_id: body.conversation_id,
      user: body.user_id || 'default-user',
      inputs: {},
    }),
  });

  // 处理流式响应
  const reader = response.body?.getReader();
  const encoder = new TextEncoder();

  return new NextResponse(
    new ReadableStream({
      async start(controller) {
        while (reader) {
          const { done, value } = await reader.read();
          if (done) break;
          controller.enqueue(value);
        }
        controller.close();
      },
    }),
    { headers: { 'Content-Type': 'text/event-stream' } }
  );
}
EOF

# 5. 本地运行
npm run dev
# 访问 http://localhost:3000
```

### 6.5 Phase 5: 集成测试（第8周）

```bash
# 1. 启动所有服务
docker compose up -d        # Dify服务
cd rag-service && uvicorn main:app --reload --port 8000  # RAG服务
cd frontend && npm run dev  # 前端

# 2. 测试完整流程
# - 访问 http://localhost:3000
# - 输入测试问题
# - 验证检索结果和LLM回答

# 3. 检查日志
docker compose logs -f api  # Dify API日志
docker compose logs -f rag-service  # RAG服务日志
```

---

## 七、本地部署完整步骤

### 7.1 一键启动脚本

```bash
#!/bin/bash
# start-all.sh - 一键启动所有服务

set -e

echo "====== 启动Dify核心服务 ======"
cd dify/docker
docker compose up -d
cd ../..

echo "====== 等待服务就绪 ======"
sleep 10

echo "====== 启动Qdrant向量数据库 ======"
docker run -d --name qdrant \
  -p 6333:6333 \
  -p 6334:6334 \
  -v $(pwd)/qdrant_storage:/qdrant/storage \
  qdrant/qdrant:latest

echo "====== 启动RAG服务 ======"
cd rag-service
uvicorn main:app --reload --port 8000 &
cd ..

echo "====== 启动前端 ======"
cd frontend
npm run dev &
cd ..

echo "====== 所有服务启动完成 ======"
echo "Dify Web: http://localhost"
echo "Dify API: http://localhost:5001"
echo "RAG Service: http://localhost:8000"
echo "Frontend: http://localhost:3000"
echo "Qdrant Dashboard: http://localhost:6333/dashboard"
```

### 7.2 停止脚本

```bash
#!/bin/bash
# stop-all.sh - 停止所有服务

echo "停止前端..."
pkill -f "next"

echo "停止RAG服务..."
pkill -f "uvicorn"

echo "停止Qdrant..."
docker stop qdrant || true
docker rm qdrant || true

echo "停止Dify..."
cd dify/docker
docker compose down
cd ../..

echo "所有服务已停止"
```

---

## 八、可选功能实现清单

### 8.1 检索算法可选增强

| 功能         | 复杂度 | 效果提升 | 建议     |
| ------------ | ------ | -------- | -------- |
| 基础向量检索 | 低     | 基准| 必须实现 |
| 关键词检索   | 低     | +10%     | 建议实现 |
| RRF融合      | 中     | +15%     | 推荐实现 |
| 查询改写     | 中     | +10%     | 可选     |
| 上下文感知   | 高     | +20%     | 可选     |
| 重排序模型   | 高     | +25%     | 可选     |

### 8.2 知识库管理方式选择

| 选项 | 实现方式 | 优点 | 缺点 |
|-----|---------|------|------|
| **A. 使用Dify内置** | 在Dify上传文档 | 简单、开箱即用 | 检索算法不可控 |
| **B. 完全自建** | 自己实现上传、分块、Embedding | 完全控制 | 开发量大 |
| **C. 混合模式（推荐）** | Dify负责文档处理，自建负责检索 | 平衡 | 架构稍复杂 |

## 九、可扩展功能：GraphRAG与GraphQL集成（分析报告时不计入）

> **说明**：以下功能为可扩展方向，适用于项目进阶阶段或特定需求场景。基础MVP阶段无需实现。

### 9.1 GraphRAG集成方案

#### 9.1.1 技术定位

GraphRAG = 知识图谱+ RAG，核心价值：
- 传统RAG：向量相似度检索 → 召回文档片段
- GraphRAG：知识图谱推理 → 发现实体关系 → 提升检索精准度和可解释性

#### 9.1.2 架构演进

```
当前架构（Phase 1）：
用户查询 → 向量检索 → 返回结果

GraphRAG增强后（Phase 2）：
用户查询
    ↓
┌─────────────────────────────────────────┐
│  检索服务（增强版）                        │
│  ├── 1. 向量检索（现有） → 召回候选文档     ││  ├── 2. 实体识别（新增） → 提取关键实体    │
│  ├── 3. 图谱查询（新增） → 发现关联实体│
│  └── 4. 结果融合 → 返回增强结果           │
└─────────────────────────────────────────┘
    ↓
Dify → LLM生成
```

#### 9.1.3 实现代码框架

```python
# retrieval/graphrag_search.py
from qdrant_client import QdrantClient
import networkx as nx
from typing import List, Dict

class GraphRAGSearch:
    """GraphRAG检索增强模块"""
    
    def __init__(self):
        self.vector_client = QdrantClient(...)
        self.graph = nx.Graph()  # 知识图谱
    
    # 读取文档时构建图谱
    def build_graph(self, documents: List[Dict]):
        """
        从文档中提取实体并构建知识图谱
        建议在离线阶段完成
        """
        for doc in documents:
            entities = self.extract_entities(doc.content)
            for entity in entities:
                self.graph.add_node(entity.name, type=entity.type)
            self.add_relations(entities)
    
    # 检索时融合图谱信息
    async def search(self, query: str, top_k: int = 10) -> List[Dict]:
        """
        GraphRAG检索流程：
        1. 向量检索召回候选文档
        2. 提取查询实体
        3. 图谱扩展发现关联实体
        4. 基于关联重排序
        """
        # 1. 向量检索召回候选
        vector_results = await self.vector_search(query, top_k)
        
        # 2. 提取查询实体
        query_entities = self.extract_entities(query)
        
        # 3. 图谱扩展：发现关联实体
        related_entities = []
        for entity in query_entities:
            related_entities.extend(
                self.get_related_entities(entity, depth=2)
            )
        
        # 4. 基于关联实体重排序
        reranked = self.rerank_by_graph(vector_results, related_entities)
        
        return reranked
    
    def extract_entities(self, text: str) -> List:
        """实体识别（可选用spaCy/HanLP/LangChain）"""
        # TODO: 实现实体识别
        pass
    
    def get_related_entities(self, entity: str, depth: int = 2) -> List:
        """通过图谱发现关联实体"""
        related = []
        for node in nx.single_source_shortest_path(self.graph, entity, cutoff=depth):
            if node != entity:
                related.append(node)
        return related
    
    def rerank_by_graph(self, results: List[Dict], entities: List) -> List[Dict]:
        """基于图谱关系重排序"""
        # TODO: 实现重排序逻辑
        pass
```

#### 9.1.4 技术选型建议

| 组件 | 推荐方案 | 说明 |
|------|---------|------|
| 实体识别 | spaCy / HanLP / LangChain | 中文推荐HanLP或LAC |
| 知识图谱存储 | NetworkX（轻量）/ Neo4j（生产） | NetworkX适合小规模，Neo4j适合大规模 |
| 图谱可视化 | D3.js / Cytoscape.js | 前端展示知识图谱 |

#### 9.1.5 GraphRAG的价值

| 价值 | 说明 |
|------|------|
| 提升召回精度 | 通过实体关系发现隐含相关性，向量检索遗漏的关联文档可通过图谱发现 |
| 增强可解释性 | 可展示"为什么推荐这篇文档"——通过实体关系路径解释 |
| 支持复杂推理 | 多跳查询（"A和B有什么关联"）可通过图谱路径推理 |
| 减少LLM幻觉 | 图谱提供结构化知识约束，降低LLM生成错误信息的概率 |

---

### 9.2 GraphQL集成方案

#### 9.2.1 技术定位

GraphQL提供灵活的API查询能力，核心价值：
- 前端可精确指定需要的字段，避免过度获取
- 单次请求可获取多资源，减少网络往返
- 强类型Schema提供清晰的契约

#### 9.2.2 引入位置

**方案A：与REST API共存（推荐）**

```
前端
    ├── REST API → Dify（现有，用于聊天）
    └── GraphQL → 检索服务（新增，用于复杂检索查询）│↓
┌─────────────────────────────────────────┐
│  GraphQL Gateway（新增）                │
│  ├── Schema: Query, Document, Entity  │
│  ├── Resolvers → 调用检索服务/向量数据库│
│  └── 单一端点灵活查询                   │
└─────────────────────────────────────────┘
```

#### 9.2.3 GraphQL Schema设计

```graphql
# schema.graphql
"""
GraphQL Schema for Smart Retrieval System
可扩展功能：支持复杂检索查询和知识图谱探索
"""

type Query {
  """检索文档"""
  searchDocuments(
    query: String!
    topK: Int
    filters: DocumentFilter
  ): SearchResult!
  
  """查询单个实体及其关联"""
  getEntity(name: String!): Entity
  
  """知识图谱查询"""
  graphQuery(
    startEntity: String!
    relationType: String
    depth: Int
  ): [GraphPath!]!
  """多跳关系查询"""
  findPath(
    fromEntity: String!
    toEntity: String!
    maxDepth: Int
  ): [GraphPath!]
}

type Document {
  id: ID!
  title: String!
  content: String!
  score: Float!
  entities: [Entity!]!
  metadata: DocumentMetadata!
}

type Entity {
  name: String!
  type: EntityType!
  """关联实体"""
  relatedEntities: [EntityRelation!]!  """相关文档"""
  documents: [Document!]!
}

type EntityRelation {
  from: Entity!
  to: Entity!
  relationType: String!
  weight: Float!
}

type GraphPath {
  """图谱路径"""
  nodes: [Entity!]!
  edges: [EntityRelation!]!
  pathLength: Int!
}

type SearchResult {
  documents: [Document!]!
  entities: [Entity!]!
  """图谱路径（GraphRAG扩展）"""
  graphPaths: [GraphPath!]
  total: Int!
}

input DocumentFilter {
  category: String
  dateRange: DateRange
  entityNames: [String!]
}

input DateRange {
  start: String!
  end: String!
}

enum EntityType {
  PERSON
  ORGANIZATION
  CONCEPT
  TECHNOLOGY
  DOCUMENT
}
```

#### 9.2.4 实现代码框架

```python
# server.py - FastAPI + GraphQL集成
from fastapi import FastAPI
from strawberry.fastapi import GraphQLRouter
import strawberry

# GraphQL Schema定义
@strawberry.type
class Query:
    @strawberry.field
    async def search(self, query: str, top_k: int = 10) -> SearchResult:
        # 调用GraphRAG检索
        results = await graphrag_search(query, top_k)
        return results
    
    @strawberry.field
    async def get_entity(self, name: str) -> Entity:
        # 查询实体信息
        entity = await get_entity_by_name(name)
        return entity

# 创建Schema
schema = strawberry.Schema(query=Query)

# FastAPI应用
app = FastAPI(title="Smart Retrieval Service")

# 挂载GraphQL
graphql_app = GraphQLRouter(schema)
app.include_router(graphql_app, prefix="/graphql")

# 保留现有REST端点供Dify调用
@app.post("/retrieval")
async def retrieval_rest(request: RetrievalRequest):
    """REST API端点 - 供Dify External Knowledge API调用"""
    return await graphrag_search(request.query, request.retrieval_setting.top_k)
```

#### 9.2.5 前端GraphQL查询

```typescript
// src/lib/graphql/queries.ts
import { gql } from '@apollo/client';

/**
 * 文档检索查询
 * 单次请求获取文档+实体+图谱路径
 */
export const SEARCH_QUERY = gql`
  query Search($query: String!, $topK: Int!) {
    searchDocuments(query: $query, topK: $topK) {
      documents {
        title
        content
        score
        entities {
          name
          type }
      }
      graphPaths {
        nodes {
          name
          type}
        edges {
          relationType
          weight
        }
      }
      total
    }
  }
`;

/**
 * 实体关联查询
 */
export const GET_ENTITY = gql`
  query GetEntity($name: String!) {
    getEntity(name: $name) {
      name
      type
      relatedEntities {
        to {
          name
          type}
        relationType
        weight
      }
    }
  }
`;
```

#### 9.2.6 GraphQL的价值

| 价值 | 说明 |
|------|------|
| 按需查询 | 前端可精确指定需要的字段，避免过度获取 |
| 单次请求多资源 | 一次请求获取文档+实体+图谱路径，减少网络往返 |
| 强类型契约 | 前后端Schema清晰，减少沟通成本 |
| 便于前端迭代 | 前端可灵活组合查询，无需后端频繁改接口 |
| 支持订阅 | 可实现实时更新（文档变更推送） |

---

### 9.3 分阶段引入建议

| 阶段 | 内容 | 说明 |
|------|------|------|
| **Phase 1** | 向量检索 + 前端REST | 当前的MVP方案，完成核心检索功能 |
| **Phase 2** | 引入GraphRAG | 在检索服务中增加实体识别和图谱查询，提升检索精度 |
| **Phase 3** | 引入GraphQL | 为前端提供灵活查询能力，支持复杂检索场景 |

### 9.4 是否值得引入？

**建议引入的情况：**
- 文档间存在复杂关联关系（技术文档、学术文献）
- 用户需要探索式检索（发现关联知识）
- 需要可解释的检索结果
- 前端需要频繁调整查询字段

**暂不引入的情况：**
- 文档独立、无复杂关联
- 简单问答场景，向量检索足够
- 项目时间紧张，优先完成MVP
- 团队对GraphQL/知识图谱不熟悉

---

## 十、成本估算

## 十一、项目文件结构

```
dify-rag-system/
├── docker-compose.yml           # Docker编排配置
├── start-all.sh                 # 一键启动脚本
├── stop-all.sh                  # 一键停止脚本
│
├── frontend/                    # Next.js前端
│   ├── src/
│   │   ├── app/
│   │   │   ├── api/chat/
│   │   │   │   └── route.ts    # 聊天API代理 🔴
│   │   │   ├── chat/
│   │   │   │   └── page.tsx    # 聊天页面 🔴
│   │   │   └── layout.tsx
│   │   ├── components/
│   │   │   ├── ChatInterface.tsx
│   │   │   └── MessageBubble.tsx
│   │   └── lib/
│   │       └── dify-client.ts
│   ├── .env.local
│   ├── package.json
│   └── next.config.js
│
├── rag-service/                 # RAG后端服务
│   ├── api/
│   │   └── retrieval.py         # /retrieval端点 🔴
│   ├── retrieval/
│   │   ├── base.py              # 基础检索 🔴
│   │   ├── rrf_fusion.py        # RRF融合 🟡
│   │   └── context_aware.py     # 上下文感知 🟡
│   ├── db/
│   │   └── qdrant_client.py     # 向量库客户端 🔴
│   ├── main.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── dify/                        # Dify本地部署（可选）
│   └── docker/
│       ├── docker-compose.yml
│       ├── .env
│       └── volumes/
│
├── qdrant_storage/              # Qdrant数据持久化
│
├── docs/
│   ├── ARCHITECTURE.md          # 架构设计文档
│   ├── API.md                   # API文档
│   └── DEPLOYMENT.md            # 部署指南
│
└── README.md
```

**图例：**
- 🔴 必须实现
- 🟡 可选实现
- 🟢 使用Dify功能或可选实现

---

## 十二、常见问题

### Q2: 如何在局域网访问？

```yaml
# docker-compose.yml 修改
services:
  web:
    ports:
      - "0.0.0.0:80:3000"  # 允许外部访问

# .env.local 修改
NEXT_PUBLIC_DIFY_API_URL=http://YOUR_LOCAL_IP:5001
```

### Q3: 如何配置多个LLM提供商？

登录Dify本地后台，在"设置 -> 模型供应商"中配置：
- 智谱AI（glm-4）
- DeepSeek（deepseek-chat）
- OpenAI（gpt-4）
- 本地Ollama（需额外配置）

### Q4: 数据会丢失吗？

Docker默认使用volume持久化：
- PostgreSQL数据：`./dify/db/`
- Redis数据：`./dify/redis/`
- Weaviate数据：`./dify/weaviate/`
- Qdrant数据：`./qdrant_storage/`

定期备份这些目录即可。

---

## 十三、总结

本方案采用**本地Docker部署 + 非侵入式二次开发**模式：

1. **完全本地运行**：所有服务在本地Docker中运行，数据不出本机
2. **检索可控**：通过External Knowledge API实现自定义检索算法
3. **能力复用**：LLM调用、工作流编排由Dify提供
4. **成本低廉**：仅需LLM API费用，其他服务免费
5. **易于调试**：所有服务本地运行，方便开发和调试

**核心API路径**：
```
用户 → Next.js(localhost:3000) 
     → Dify API(localhost:5001) 
     → RAG Service(localhost:8000) 
     → Qdrant(localhost:6333)
     → 返回结果
```

---

## 十四、参考资料

- [Dify官方文档](https://docs.dify.ai/)
- [Dify GitHub](https://github.com/langgenius/dify)
- [External Knowledge API](https://docs.dify.ai/guides/knowledge-base/external-knowledge-api)
- [Qdrant文档](https://qdrant.tech/documentation/)
- [FastAPI文档](https://fastapi.tiangolo.com/)
- [Next.js文档](https://nextjs.org/docs)
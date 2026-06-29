# Synapse — 自进化 AI 知识库

基于 Obsidian + DeepSeek API 的个人第二大脑，用 AI 驱动知识的摄入、消化、检索与自动生长。

## 快速启动

```bash
# 1. 配置 API Key
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY

# 2. 启动全部服务
docker compose up -d

# 3. 访问
# 前端: http://localhost:4321
# API 文档: http://localhost:8000/docs
# Neo4j Browser: http://localhost:7474
# 健康检查: http://localhost:8000/health/status

# 4. 用 Obsidian 打开 vault/ 目录作为 Vault
```

## 架构

```
Astro + React (前端) → FastAPI (后端) → DeepSeek API (AI)
                                        ↓
                         PostgreSQL ← Neo4j ← Redis
                              ↓
                        Obsidian Vault
```

## 核心功能

- **摄入引擎**: URL/PDF/arXiv 自动下载 → AI 摘要 → 知识点拆分 → 交叉分析 → 写入 Vault
- **消化引擎**: 苏格拉底式 4 级提问，引导深度思考
- **输出引擎**: 周报摘要、领域知识图谱、代码教程、闪卡自动生成
- **检索管道**: BM25 + 向量 + 图谱 + 时间衰减 → RRF 融合 → Cross-Encoder 精排 → Graph RAG
- **三层记忆**: 工作记忆(Redis) → 短期记忆(PG) → 长期记忆(PG+Neo4j)
- **工具调用**: DeepSeek Function Calling + MCP 可插拔生态
- **Harness 约束**: 代码/笔记/学习/安全四层工程纪律

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | Astro 5, React 18, Tailwind CSS 3, D3.js |
| 后端 | Python 3.12, FastAPI, Uvicorn |
| AI | DeepSeek API (Chat + Embedding) |
| 数据库 | PostgreSQL 16 + pgvector, Neo4j 5, Redis 7 |
| 搜索 | BM25 + Dense + Graph + Recency → RRF → Cross-Encoder |

## Vault 结构

见 `vault/home.md` 和设计文档 `docs/superpowers/specs/2026-06-02-ai-knowledge-base-design.md`

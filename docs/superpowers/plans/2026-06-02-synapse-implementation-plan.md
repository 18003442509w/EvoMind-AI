# Synapse Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development to implement this plan task-by-task.

**Goal:** Build a self-evolving AI knowledge base with Obsidian vault, DeepSeek API, hybrid retrieval, and three-tier memory.

**Architecture:** Modular monolith — FastAPI backend + Astro/React frontend, 6 Docker services, file-driven data (Obsidian Vault is source of truth).

**Tech Stack:** Python 3.12, FastAPI, Astro 5, React 18, PostgreSQL 16 + pgvector, Neo4j 5, Redis 7, DeepSeek API, BGE-Reranker-v2.

---

## Phase 1: Project Scaffolding + Core Infrastructure ✅

- [x] Directory structure (60+ files)
- [x] Docker Compose (6 services)
- [x] FastAPI skeleton with health endpoint
- [x] Astro + React skeleton (10 pages, dark theme)
- [x] Database models (Note, Concept, SearchLog, MemorySummary, IntakeLog)
- [x] Config files (harness.yaml, mcp_servers.yaml, subscriptions.yaml)
- [x] Vault structure (templates, meta, home)
- [x] Reranker server (BGE-Reranker-v2)
- [x] Tests: health liveness

## Phase 2: Intake Engine ✅

- [x] Web crawler (readability extraction)
- [x] arXiv API client
- [x] PDF text extractor
- [x] YouTube transcript stub
- [x] AI preprocessing (summary + knowledge point extraction)
- [x] Cross-analysis engine (similarities, contradictions, gaps, suggestions)
- [x] Vault writer (inbox, notes, source metadata)
- [x] Dual-channel intake route (instant + read_later)

## Phase 3: Retrieval Pipeline ✅

- [x] Query intent analyzer (4 intents + adaptive weights)
- [x] BM25 search (PostgreSQL ts_rank)
- [x] Vector search (pgvector cosine similarity)
- [x] Graph traversal (Neo4j 1-3 hop)
- [x] Recency-weighted search
- [x] RRF fusion (k=60, 4-path merge)
- [x] Cross-Encoder rerank (BGE-Reranker-v2 HTTP)
- [x] Graph RAG enrichment (neighbor context)
- [x] Search logging for evaluation

## Phase 4: Digest + Output Engines ✅

- [x] Socratic question engine (4 levels, auto escalate/de-escalate)
- [x] Thought logger (append to notes + code experiments)
- [x] Weekly digest generator (Karpathy-style, Mermaid graphs)
- [x] Domain map generator (concept tree + heatmap + learning path)
- [x] Tutorial generator (theory + code + visualization)
- [x] Flashcard generator (Anki CSV export)

## Phase 5: Memory System + Tools ✅

- [x] L1 working memory (Redis, 30min TTL, slide window + anchor)
- [x] L2 short-term memory (PG + Redis, 7-day TTL, auto-trim)
- [x] L3 long-term memory (PG + Neo4j, weekly downgrade)
- [x] File system tools (vault sandbox)
- [x] Web tools (fetch_url, search_arxiv, get_github_repo)
- [x] Knowledge tools (query_graph, get_context, get_note_content)
- [x] MCP registry (7 pluggable servers)
- [x] Tool execution sandbox (domain whitelist, path limit, 30s timeout)
- [x] Full chat route with Function Calling + WebSocket streaming

## Phase 6: Harness + Eval + Finishing ✅

- [x] Constraint engine (code quality, note quality, workflow guard, stale check)
- [x] Retrieval evaluator (Recall, Precision, MRR, NDCG, Hit Rate, ablation)
- [x] Cache monitor (3-level hit rate tracking)
- [x] Quality metrics (confidence distribution, fabrication rate)
- [x] Self-healing module (reconnection strategies, recommendations)
- [x] Dashboard route (overview + metrics + ablation + quality)

---

## Next Steps (Future Iterations)

- [ ] E2E tests with Playwright
- [ ] Neo4j graph schema initialization (run neo4j_init.cypher on first start)
- [ ] YouTube transcript extraction (yt-dlp integration)
- [ ] Full PDF parsing (PyMuPDF/pypdf integration)
- [ ] RSS feed parser with scheduling
- [ ] MCP server Docker container definitions
- [ ] CI/CD pipeline configuration
- [ ] Front-end React Island components (KnowledgeGraph, SocraticDialog, etc.)

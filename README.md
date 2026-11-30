# RepoPulse

**RepoPulse** is an AI Bug & Codebase Investigator with an Evaluation Harness.

A user submits a Git repository URL (or a local path) together with a bug
report or issue description. An autonomous, tool-using AI agent inspects the
repository, searches code semantically and structurally, reads files, identifies
the root cause, and proposes a grounded fix. Users can also run an Evaluation
Harness against benchmark test cases to measure agent accuracy.

> **Status:** Phase 1 — monorepo scaffolding, architecture decisions, and
> infrastructure. No application code yet. See
> [Development roadmap](#development-roadmap).

---

## Architecture

```text
SvelteKit (Frontend) ──REST / SSE──> FastAPI (Agent Loop & Harness) ──gRPC/Protobuf──> Rust Service (Repo Indexer & AST/Text Search)
                                           │
                                           ├──> PostgreSQL + pgvector (Code Chunks, Embeddings, Traces, Eval Metrics)
                                           └──> LLM Provider API (OpenAI-compatible Tool Calling & Embeddings)
```

### Components

| Component | Path | Responsibility |
| --- | --- | --- |
| **Frontend** | `/frontend` | SvelteKit (Vite) + TypeScript + TailwindCSS. Repo indexing form, live agent investigation view (streaming tool calls & reasoning), root cause & patch viewer, evaluation harness dashboard. Testing: Vitest + Playwright. |
| **Backend API & Agent Orchestrator** | `/backend` | Python 3.12+, FastAPI, SQLAlchemy (async), Alembic, Pydantic v2. REST API + Server-Sent Events (SSE) for streaming agent steps; tool-calling agent loop (`list_files`, `search_code`, `semantic_search`, `read_file`); gRPC client to the Rust service; evaluation harness runner (`/backend/eval`). Testing: pytest + httpx. |
| **Code Indexer & Search Microservice** | `/indexer` | Rust, `tonic` (gRPC), `prost`, `walkdir`, `ignore` (respects `.gitignore`). Fast repository cloning/scanning, code chunk extraction with line numbers, structural/regex symbol search, safe file reads. Testing: `cargo test`. |
| **Protobuf contracts** | `/proto` | Shared `.proto` definitions (`indexer.proto`, added in Phase 2). |
| **Database** | PostgreSQL 16 + `pgvector` | Tables: `repositories`, `code_chunks` (with `vector` column), `investigations`, `agent_steps` (tool call traces), `eval_runs`. |

### Infrastructure, docs & CI/CD

- `docker-compose.yml` at root: PostgreSQL (`pgvector`) in Phase 1; Rust `indexer`,
  Python `backend`, and SvelteKit `frontend` are added in later phases so that
  `docker compose up --build` starts the full stack.
- `.github/workflows/ci.yml` (Phase 7): linting (`clippy`, `ruff`, `eslint`),
  tests (`cargo test`, `pytest`, `vitest`), and a Docker build check.
- `/docs/adr/`: Architecture Decision Records.

---

## Repository layout

```text
repopulse/
├── frontend/          # SvelteKit + TypeScript + TailwindCSS (Phase 6)
├── backend/           # FastAPI + SQLAlchemy async + Alembic (Phase 3+)
│   └── eval/          # Evaluation Harness runner (Phase 5)
├── indexer/           # Rust + tonic + prost gRPC service (Phase 2)
├── proto/             # Protobuf contracts (Phase 2: indexer.proto)
├── docs/
│   └── adr/           # Architecture Decision Records
├── docker-compose.yml # Local infrastructure
├── .env.example       # Configuration template
├── .gitignore
├── AGENTS.md          # Agent/build instructions
└── README.md
```

---

## Tech stack

| Area | Choice |
| --- | --- |
| Frontend | TypeScript, SvelteKit (Vite), TailwindCSS; Vitest; Playwright |
| Backend | Python 3.12+, FastAPI, SQLAlchemy (async), Alembic, Pydantic v2; pytest + httpx |
| Indexer | Rust, `tonic`, `prost`, `walkdir`, `ignore`; `cargo test` |
| Database | PostgreSQL 16 + `pgvector` |
| Contracts | Protocol Buffers (gRPC) between backend and indexer |
| LLM | OpenAI-compatible tool calling + embeddings (OpenAI or local Ollama) |
| Streaming | Server-Sent Events (SSE) |
| Containerization | Docker + Docker Compose |

---

## Prerequisites

For Phase 1 infrastructure:

- **Docker** and **Docker Compose v2** (`docker compose`, not `docker-compose` v1).

For local development in later phases:

- **Node.js 20+** (frontend)
- **Python 3.12+** (backend)
- **Rust** (stable toolchain, indexer)
- A reachable **PostgreSQL 16 + pgvector** (provided by Docker Compose)

---

## Setup

```bash
# 1. Clone the repository
git clone <repository-url> repopulse
cd repopulse

# 2. Create your local configuration
cp .env.example .env
# Edit .env: set OPENAI_API_KEY, or point OPENAI_BASE_URL at a local model.

# 3. Start infrastructure (PostgreSQL 16 + pgvector)
docker compose up -d db

# 4. Verify it is healthy
docker compose ps
```

Full stack (available from Phase 7, once every service has a Dockerfile):

```bash
docker compose up --build
```

### Local model (Ollama)

RepoPulse talks to any **OpenAI-compatible** endpoint. To use a local model:

```bash
# in .env
OPENAI_BASE_URL=http://localhost:11434/v1
OPENAI_API_KEY=ollama          # any non-empty value
OPENAI_MODEL=llama3.1
OPENAI_EMBEDDING_MODEL=nomic-embed-text
```

---

## Configuration

All configuration lives in `.env` (copy from `.env.example`; never commit real
secrets). Highlights:

- `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_EMBEDDING_MODEL` —
  OpenAI-compatible LLM provider; works with OpenAI or local Ollama.
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST`,
  `POSTGRES_PORT`, `DATABASE_URL` — database connection.
- `INDEXER_GRPC_ADDR` — Rust indexer gRPC address.
- `PUBLIC_API_BASE_URL` — backend base URL for the frontend.

See `.env.example` for the full list.

---

## Testing (TDD)

RepoPulse is built with strict **Test-Driven Development**: write tests or
contracts first, run them, then implement until they pass. Per service:

```bash
# Backend
cd backend && pytest

# Indexer
cd indexer && cargo test

# Frontend
cd frontend && npm run test        # Vitest unit/component
cd frontend && npm run test:e2e    # Playwright E2E
```

Phase 1 contains no application code yet; infrastructure is verified with
terminal checks (file presence, `docker-compose.yml` validity, database
health).

---

## Engineering trade-offs

- **Rust + gRPC indexer vs in-process Python.** A separate Rust microservice
  gives memory safety, predictable performance on large repositories, and a
  language-neutral Protobuf contract. Cost: an extra network hop, Protobuf
  schema versioning, and more moving parts. See
  [ADR-001](docs/adr/001-rust-grpc-code-indexer.md).
- **PostgreSQL + pgvector vs a dedicated vector database.** Keeping embeddings
  next to relational data simplifies operations, transactions, and backups;
  one database to run. Cost: vector search at very large scale may later need a
  specialized store or index tuning.
- **Tool-using agent + streamed traces vs one-shot RAG.** Structured tool
  calling lets the agent gather evidence iteratively, keeps every step auditable
  (`agent_steps`), and streams progress over SSE. Cost: more LLM calls and
  latency than a single retrieval-and-answer pass. See
  [ADR-002](docs/adr/002-tool-using-agent-loop.md).
- **Grounded fixes.** The agent must read real file contents and cite exact
  locations; it never invents code. Cost: cannot answer without inspecting the
  repository.
- **OpenAI-compatible provider abstraction.** A single interface
  (`OPENAI_BASE_URL` + `OPENAI_API_KEY`) supports OpenAI, Ollama, vLLM, LM
  Studio, etc. Cost: feature parity (tool calling, embeddings) varies by
  provider/model.
- **FastAPI async + SQLAlchemy async.** Concurrency for SSE streaming and I/O
  without blocking. Cost: async discipline required throughout.
- **Monorepo.** One repo for frontend, backend, indexer, protobuf contracts,
  and docs; shared CI; simpler local setup. Cost: repo size and broader CI
  scope.
- **Strict TDD + clean architecture.** Tests first; business logic independent
  of frameworks and I/O. Cost: upfront effort and more test code.
- **Evaluation harness as first-class feature.** Benchmark cases measure agent
  accuracy over time and guard against regressions. Cost: curated benchmark
  data and compute. See [ADR-003](docs/adr/003-eval-harness-design.md).

---

## Architecture Decision Records

- [ADR-001: Rust gRPC code indexer](docs/adr/001-rust-grpc-code-indexer.md)
- [ADR-002: Tool-using agent loop](docs/adr/002-tool-using-agent-loop.md)
- [ADR-003: Evaluation harness design](docs/adr/003-eval-harness-design.md)

---

## Development roadmap

1. **Phase 1 — Monorepo Setup, ADRs & Infrastructure** *(current)*
2. **Phase 2 — Protobuf Contract & Rust Code Indexer** (`/indexer`, `/proto/indexer.proto`)
3. **Phase 3 — Database Schema & FastAPI Core** (`/backend`)
4. **Phase 4 — Indexing Pipeline & Tool-Using Agent** (SSE streaming)
5. **Phase 5 — Evaluation Harness** (`/backend/eval`)
6. **Phase 6 — SvelteKit Frontend** (`/frontend`)
7. **Phase 7 — CI/CD & Full Stack Verification** (`.github/workflows/ci.yml`, `docker compose up --build`)

See `AGENTS.md` for the full engineering rules and per-phase scope.

---

## License

TBD.

# AGENTS.md — RepoPulse Engineering Guidelines

This file defines repository conventions, architectural boundaries, and verification rules for AI coding assistants (Claude Code, OpenCode, Codex) working in this codebase.

## Architecture Overview
- `/frontend`: SvelteKit + TypeScript + TailwindCSS (UI, SSE stream consumer, eval dashboard).
- `/backend`: Python 3.12 + FastAPI + async SQLAlchemy + Alembic (Agent loop, tool calling, evaluation harness).
- `/indexer`: Rust + `tonic` (gRPC) + `prost` (Fast repository scanning, symbol search, safe file reading).
- `/proto`: Single source of truth for gRPC contracts (`indexer.proto`). Never edit generated stubs manually.
- `/docs/adr`: Architecture Decision Records explaining key technical trade-offs.

## Mandatory Engineering Rules
1. **Language:** All code, docstrings, comments, commit messages, and documentation must be written in English (CEFR B2+).
2. **TDD Workflow:** Write or update failing unit/integration tests before implementing feature logic.
3. **Verification:** Before concluding any task, run the relevant test suite and linters:
   - Rust: `cargo test` and `cargo clippy -- -D warnings`
   - Python: `pytest` and `ruff check .`
   - Frontend: `npm run test` and `npm run check`
4. **Security:** Never hardcode API keys, database credentials, or secrets. Always read from environment variables documented in `.env.example`.
5. **Commits:** Follow Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).

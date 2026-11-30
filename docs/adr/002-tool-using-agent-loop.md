# ADR-002: Tool-Using Agent Loop

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** RepoPulse core team

## Context

RepoPulse's core feature is an autonomous agent that, given a repository and a
bug report, finds the **root cause** and proposes a **grounded fix**. The agent
cannot know the codebase in advance; it must gather evidence from the actual
repository, and every claim must be verifiable against real file contents.

We need a design that is:

- **grounded** — conclusions cite files and line ranges actually read,
- **auditable** — every step (tool call, arguments, result, reasoning) is
  recorded and streamed to the user,
- **robust** — tool errors are returned to the model so it can recover; the
  loop cannot run forever,
- **testable** — LLM and tools are injected so `pytest` can mock them,
- **provider-agnostic** — any OpenAI-compatible tool-calling model (OpenAI or
  local Ollama) can drive it.

## Decision

Implement a **tool-using agent loop** in the FastAPI backend (`/backend`),
orchestrating an OpenAI-compatible LLM with **structured tool calling**.

### Tools exposed to the agent (Phase 4)

- `list_files` — list repository files (backed by Rust `ListFiles`).
- `search_code` — structural / regex / symbol search (backed by Rust
  `SearchCode`; the backend feature list also refers to this as symbol search).
- `semantic_search` — embedding similarity over `code_chunks` in `pgvector`.
- `read_file` — read a file or line range with line numbers (backed by Rust
  `ReadFile`; safe path resolution).

### Loop contract

1. System prompt states the goal (find root cause, propose grounded fix),
   rules (only cite content actually read; do not invent files; prefer evidence;
   stop when confident), and output schema.
2. The model receives the bug report; it emits either tool calls or a final
   answer. Tool calls are executed against the Rust indexer and/or `pgvector`.
3. Tool results (including errors) are appended to the conversation; the loop
   continues until a final structured answer is produced or an iteration cap is
   reached (bounded, no infinite loops).
4. Every step is persisted in `agent_steps` (`investigations` parent) and
   **streamed via Server-Sent Events (SSE)** so the UI shows live tool calls
   and reasoning.
5. The final answer includes root cause, evidence (file + line ranges), and a
   suggested patch/diff grounded in read content.

### Architecture

- Business logic (loop, prompt assembly, scoring) is framework-agnostic;
  FastAPI/SSE, the LLM client, and the gRPC client are injected adapters.
- LLM access goes through a thin `LLMClient` abstraction speaking the
  OpenAI-compatible API (`OPENAI_BASE_URL` + `OPENAI_API_KEY`).
- Strict **TDD**: tests use mocked LLM and mocked gRPC/`pgvector` tools.

## Consequences

### Positive

- Verifiable, auditable investigations; no hallucinated file contents.
- Real-time UX via SSE; replayable traces stored in `agent_steps`.
- Works with any OpenAI-compatible provider, including local Ollama.
- Testable in isolation with mocks; iteration cap bounds cost and latency.

### Negative

- More LLM calls and higher latency than single-shot RAG.
- Context-window pressure on long investigations (needs truncation/summarize).
- Depends on model quality at structured tool calling.
- More code than a simple prompt pipeline.

## Alternatives considered

- **One-shot RAG (retrieve once, answer).** Simpler and cheaper; rejected
  because a single retrieval pass cannot iteratively refine queries or verify
  findings, hurting root-cause accuracy.
- **Free-form ReAct text parsing.** No provider-native tool calling; rejected
  for reliability — structured tool calling is cleaner and less error-prone.
- **Multi-agent / sub-agent decomposition.** More parallelism; rejected for
  Phase 4 simplicity; can be layered on later since tools are explicit.
- **Fine-tuned model without tools.** Cannot inspect a repository at runtime;
  rejected.

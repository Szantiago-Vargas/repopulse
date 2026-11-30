# ADR-001: Rust gRPC Code Indexer

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** RepoPulse core team

## Context

RepoPulse must inspect arbitrary Git repositories and answer questions about
their code. The core operations are:

- clone or scan a repository quickly,
- walk the file tree while respecting `.gitignore` and skipping binaries,
- extract code chunks and functions **with accurate line numbers**,
- perform fast structural and regex **symbol search**,
- read individual file contents **safely** (no path traversal outside the repo
  root, no secrets exfiltration through odd paths).

The main backend is Python (FastAPI). Doing heavy repository scanning and
search inside the Python process would compete with async request handling for
the GIL, make cancellation harder, and couple repository logic to the web
framework. We also want a stable, language-neutral contract so the backend and
indexer can evolve independently.

## Decision

Implement a **separate Rust microservice**, `/indexer`, that exposes a **gRPC**
API using `tonic` + `prost`, with the contract defined in
`/proto/indexer.proto`.

- **Language:** Rust (memory safety, speed, no GC pauses, single static binary).
- **Transport:** gRPC/Protobuf (typed, versioned, streaming-friendly contract;
  `tonic` + `prost`).
- **RPCs (Phase 2):** `IndexRepo`, `SearchCode`, `ReadFile`, `ListFiles`.
- **File walking:** `walkdir` + `ignore` crate, honoring `.gitignore`,
  `.git/info/exclude`, and global gitignore; skipping `.git`, binaries, and
  files above a size limit.
- **Chunking:** extract code chunks/functions with `start_line`/`end_line`
  (1-based, inclusive) so every result can be cited precisely.
- **Safe reads:** resolve paths against the repository root; reject absolute
  paths and `..` escapes; cap file size.
- **Separation of concerns:** the indexer does **no** LLM calls, no embeddings,
  and no database writes. Embeddings and persistence stay in the backend.
- **Contract tests first (TDD):** `cargo test` for scanning, chunking with line
  numbers, symbol search, and safe file reads before/alongside implementation.

## Consequences

### Positive

- Fast, predictable scanning on large repositories without blocking the Python
  event loop.
- Memory-safe handling of untrusted repository contents.
- Stable Protobuf contract decouples backend and indexer versions; generated
  stubs on both sides.
- Single small Rust binary; easy to containerize and scale independently.
- Reusable by other future consumers, not just FastAPI.

### Negative

- Extra operational component (one more container/process, health checks).
- Protobuf schema versioning discipline required (`buf`, additive changes).
- Small amount of glue code for Python gRPC stub generation.
- Team needs Rust familiarity for indexer changes.

## Alternatives considered

- **In-process Python indexing (e.g. `os.walk` + regex).** Simpler, no extra
  service; rejected for performance, GIL contention, and weaker safety on
  untrusted repos.
- **tree-sitter in Python.** Rich structural parsing; rejected to avoid heavy
  native bindings in the backend and to keep a lean contract; can still be
  added inside the Rust service later.
- **HTTP/JSON instead of gRPC.** Simpler debugging; rejected because gRPC gives
  a strongly typed, versioned, streaming contract with low overhead.
- **Ripgrep as a subprocess.** Excellent search; rejected because we need a
  long-running service, safe reads, chunking, and a stable API, not CLI output
  parsing.

# ADR-003: Evaluation Harness Design

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** RepoPulse core team

## Context

An autonomous investigation agent is only useful if its accuracy can be
measured. "It found the bug" is subjective; we need **repeatable, quantitative**
evidence that changes to prompts, tools, models, or retrieval improve (or at
least do not regress) agent performance.

We need a harness that:

- runs the **same production agent loop** against **known bug scenarios**,
- scores concrete, checkable outcomes,
- stores results over time for comparison,
- is itself tested with `pytest` and runnable in CI,
- is isolated and reproducible (no shared state between cases; no network in
  scoring).

## Decision

Build an **Evaluation Harness** in `/backend/eval` (Phase 5) with a benchmark
runner, `harness.py`.

### Dataset

A sample dataset, `benchmark_cases.json`, lists cases. Each case contains:

- `id`, `description`,
- `repo` (a fixture repository path/URL; small synthetic repos in tests),
- `bug_report` (the issue text given to the agent),
- `expected_target_file` (file that contains the bug),
- `expected_root_cause` (text/keywords describing the true root cause),
- optional `expected_patch_hints`.

### Runner

1. For each case, check out / copy the fixture repo into an isolated temporary
   directory.
2. Run the production agent loop (same code path as real investigations) with a
   fixed model configuration and iteration cap; tools hit the real indexer and
   a scratch database (or mocked adapters in unit tests).
3. Capture the full `agent_steps` trace and the final structured answer.

### Scoring (deterministic, no LLM-as-judge for the core metric)

- **target_file_identified:** the agent names `expected_target_file`.
- **root_cause_identified:** the agent's root-cause text matches
  `expected_root_cause` (normalized substring / keyword match; pluggable
  matcher).
- **pass:** both are true.
- Aggregate metrics: `total`, `passed`, `failed`, `pass_rate`, plus per-case
  detail. (An optional LLM-as-judge secondary score can be added later; it is
  not required for `pass`.)

### Persistence

Results are stored in the `eval_runs` table: run id, timestamp, model/config,
dataset version, totals, per-case results (JSON), and duration. This keeps a
history to compare runs.

### Tests (TDD)

`pytest` covers: dataset parsing, isolation, scoring (true/false positives,
matching rules), metric aggregation, persistence to `eval_runs`, and an
end-to-end run with a mocked LLM and mocked tools.

## Consequences

### Positive

- Objective, repeatable accuracy metric; regression protection for prompts,
  tools, and model changes.
- Reuses the production agent path, so evals reflect real behavior.
- Small synthetic fixtures make tests fast and hermetic; results are
  reproducible and comparable across runs.
- Stored history in `eval_runs` enables dashboards (Phase 6).

### Negative

- Curating high-quality benchmark cases takes effort and ongoing maintenance.
- Deterministic matching can miss semantically correct but differently worded
  answers; needs care in matcher design (and optional secondary judge).
- Runs consume LLM + indexing compute; CI runs should use mocks or a small
  subset.

## Alternatives considered

- **Manual human review only.** No automation or regression tracking; rejected.
- **LLM-as-judge as the sole metric.** Flexible but noisy and costly; rejected
  as the core metric, kept optional secondary.
- **External eval frameworks.** More features; rejected for Phase 5 to keep a
  small, well-tested, integrated harness; can wrap later.
- **Scoring only final text similarity.** Ignores whether the agent actually
  read the right file; rejected in favor of target-file + root-cause checks.

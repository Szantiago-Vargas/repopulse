"""Evaluation Harness benchmark runner.

Executes the production agent loop against known bug scenarios, scores whether
the target file and root cause were identified, and stores metrics in
`eval_runs`. See ADR-003.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.agent import Agent, AgentEvent
from app.agent.embeddings import EmbeddingClient, NoopEmbeddings
from app.agent.llm import LLMClient
from app.agent.tools import IndexerToolExecutor
from app.indexer.client import IndexerClient
from app.models.eval_run import EvalRun
from eval.dataset import EvalCase, load_benchmark_cases, resolve_repo_path
from eval.scoring import CaseScore, FinalAnswer, RootCauseMatcher, score_case


@dataclass
class EvalCaseResult:
    case_id: str
    passed: bool
    target_file_identified: bool
    root_cause_identified: bool
    score: CaseScore
    error: str | None = None


@dataclass
class EvalReport:
    """Aggregate evaluation run."""

    total: int
    passed: int
    failed: int
    pass_rate: float
    results: list[EvalCaseResult] = field(default_factory=list)

    @property
    def metrics(self) -> dict[str, Any]:
        total = max(1, self.total)
        return {
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "pass_rate": self.pass_rate,
            "target_file_rate": sum(1 for r in self.results if r.target_file_identified) / total,
            "root_cause_rate": sum(1 for r in self.results if r.root_cause_identified) / total,
        }


def _final_answer_from(events: list[AgentEvent]) -> FinalAnswer:
    for e in reversed(events):
        if e.kind == "final":
            d = e.data
            return FinalAnswer(
                root_cause=d.get("root_cause"),
                suggested_patch=d.get("suggested_patch"),
                summary=d.get("summary"),
                evidence=d.get("evidence"),
                raw=d.get("raw"),
            )
    return FinalAnswer()


class EvaluationHarness:
    """Benchmark runner over known bug scenarios (TDD-tested; LLM/tools injected)."""

    def __init__(
        self,
        llm: LLMClient,
        indexer: IndexerClient,
        embedder: EmbeddingClient | None = None,
        matcher: RootCauseMatcher | None = None,
        max_iterations: int = 12,
        model: str | None = None,
    ) -> None:
        self.llm = llm
        self.indexer = indexer
        self.embedder = embedder or NoopEmbeddings()
        self.matcher = matcher
        self.max_iterations = max_iterations
        self.model = model

    async def run_case(self, case: EvalCase, repo_path: Path) -> EvalCaseResult:
        """Run one case in an isolated copy of the repo."""
        error: str | None = None
        events: list[AgentEvent] = []

        with tempfile.TemporaryDirectory(prefix="repopulse-eval-") as tmp:
            work = Path(tmp) / "repo"
            try:
                if await asyncio.to_thread(repo_path.is_dir):
                    await asyncio.to_thread(shutil.copytree, repo_path, work, dirs_exist_ok=True)
                else:
                    work.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                error = f"failed to prepare repo: {exc}"
                work = repo_path

            repo_root = str(work)
            executor = IndexerToolExecutor(
                self.indexer,
                repo_root,
                session=None,  # harness scoring does not require persisted embeddings
                repository_id=None,
                embedder=self.embedder,
            )
            agent = Agent(self.llm, executor, max_iterations=self.max_iterations, model=self.model)

            try:
                async for event in agent.run(case.bug_report, repo_root, case.id):
                    events.append(event)
            except Exception as exc:  # noqa: BLE001 - record per-case failure, keep going
                error = str(exc)
                events.append(AgentEvent("error", {"message": str(exc)}))

        answer = _final_answer_from(events)
        score = score_case(
            case.id, case.expected_target_file, case.expected_root_cause, answer, events, matcher=self.matcher
        )
        passed = score.passed and error is None
        return EvalCaseResult(
            case_id=case.id,
            passed=passed,
            target_file_identified=score.target_file_identified,
            root_cause_identified=score.root_cause_identified,
            score=score,
            error=error,
        )

    async def run_benchmark(self, cases: list[EvalCase], repo_paths: dict[str, Path]) -> EvalReport:
        """Run all cases; repo_paths maps case.id -> local repo path."""
        results: list[EvalCaseResult] = []
        for case in cases:
            repo_path = repo_paths.get(case.id, Path(case.repo))
            try:
                results.append(await self.run_case(case, repo_path))
            except Exception as exc:  # noqa: BLE001
                empty = score_case(
                    case.id, case.expected_target_file, case.expected_root_cause, FinalAnswer(), [], self.matcher
                )
                results.append(
                    EvalCaseResult(
                        case_id=case.id,
                        passed=False,
                        target_file_identified=False,
                        root_cause_identified=False,
                        score=empty,
                        error=str(exc),
                    )
                )

        passed = sum(1 for r in results if r.passed)
        total = len(results)
        return EvalReport(
            total=total,
            passed=passed,
            failed=total - passed,
            pass_rate=(passed / total) if total else 0.0,
            results=results,
        )


async def run_benchmark_from_dataset(
    harness: EvaluationHarness,
    dataset_path: str | Path,
) -> EvalReport:
    """Load `benchmark_cases.json`, resolve repo paths, run."""
    cases = load_benchmark_cases(dataset_path)
    repo_paths = {c.id: resolve_repo_path(c, dataset_path) for c in cases}
    return await harness.run_benchmark(cases, repo_paths)


async def store_eval_run(
    session: AsyncSession,
    report: EvalReport,
    *,
    name: str = "eval",
    dataset_version: str | None = None,
    model: str | None = None,
) -> EvalRun:
    """Persist an `EvalRun` row in `eval_runs`."""
    run = EvalRun(
        name=name,
        dataset_version=dataset_version,
        model=model,
        total=report.total,
        passed=report.passed,
        failed=report.failed,
        pass_rate=report.pass_rate,
        metrics=report.metrics,
        results=[
            {
                "case_id": r.case_id,
                "passed": r.passed,
                "target_file_identified": r.target_file_identified,
                "root_cause_identified": r.root_cause_identified,
                "error": r.error,
                "detail": r.score.detail,
            }
            for r in report.results
        ],
    )
    session.add(run)
    await session.commit()
    await session.refresh(run)
    return run


def serialize_report(report: EvalReport) -> str:
    """JSON rendering of an `EvalReport`."""
    return json.dumps(
        {
            "total": report.total,
            "passed": report.passed,
            "failed": report.failed,
            "pass_rate": report.pass_rate,
            "metrics": report.metrics,
            "results": [
                {
                    "case_id": r.case_id,
                    "passed": r.passed,
                    "target_file_identified": r.target_file_identified,
                    "root_cause_identified": r.root_cause_identified,
                    "error": r.error,
                }
                for r in report.results
            ],
        },
        indent=2,
    )

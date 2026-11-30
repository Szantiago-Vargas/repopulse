"""Evaluation harness tests with mocked LLM + mocked gRPC tools."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.embeddings import NoopEmbeddings
from app.agent.llm import LLMResponse
from app.models.eval_run import EvalRun
from eval.dataset import EvalCase
from eval.harness import EvaluationHarness, run_benchmark_from_dataset, store_eval_run

DATASET = Path(__file__).resolve().parents[1] / "eval" / "benchmark_cases.json"
FIXTURE = Path(__file__).resolve().parents[1] / "eval" / "fixtures" / "off_by_one"


class FakeLLM:
    """Returns a scripted final answer."""

    def __init__(self, answer: dict) -> None:
        self.answer = answer

    async def chat_with_tools(self, messages, tools, model=None):  # noqa: ANN001,ANN201
        return LLMResponse(content=json.dumps(self.answer))


class FakeIndexer:
    """Mocked Rust gRPC indexer."""

    async def index_repo(self, *a, **k): ...  # noqa: ANN001,ANN201,ANN202

    async def list_files(self, *a, **k):  # noqa: ANN001,ANN201,ANN202
        return []

    async def search_code(self, *a, **k):  # noqa: ANN001,ANN201,ANN202
        return []

    async def read_file(self, repo_path, file_path, start_line=0, end_line=0, max_bytes=0):  # noqa: ANN001,ANN201
        from app.indexer.client import ReadResult

        return ReadResult(
            file_path=file_path, content="", total_lines=0, start_line=0, end_line=0, truncated=False, language=""
        )


def _case() -> EvalCase:
    return EvalCase(
        id="off_by_one_sum",
        bug_report="total_upto(3) returns 3 but should return 6.",
        expected_target_file="range_total.py",
        expected_root_cause="off-by-one: range excludes n; should be range(1, n + 1)",
        repo=str(FIXTURE),
    )


def _harness(answer: dict) -> EvaluationHarness:
    return EvaluationHarness(llm=FakeLLM(answer), indexer=FakeIndexer(), embedder=NoopEmbeddings(dim=8))  # type: ignore[arg-type]


async def test_run_case_passing() -> None:
    h = _harness(
        {
            "root_cause": "off-by-one: range(1, n) excludes n; should be range(1, n + 1)",
            "evidence": [{"file": "range_total.py", "start_line": 4, "end_line": 4}],
            "suggested_patch": "for i in range(1, n + 1):",
            "summary": "loop excludes last element",
        }
    )
    result = await h.run_case(_case(), FIXTURE)
    assert result.passed
    assert result.target_file_identified
    assert result.root_cause_identified


async def test_run_case_failing_wrong_file() -> None:
    h = _harness({"root_cause": "off-by-one range excludes n", "evidence": [{"file": "something_else.py"}]})
    result = await h.run_case(_case(), FIXTURE)
    assert not result.passed
    assert not result.target_file_identified


async def test_run_case_isolated_copy_does_not_mutate_original() -> None:
    before = (FIXTURE / "range_total.py").read_text()
    h = _harness({"root_cause": "off-by-one", "evidence": [{"file": "range_total.py"}]})
    await h.run_case(_case(), FIXTURE)
    after = (FIXTURE / "range_total.py").read_text()
    assert before == after


async def test_run_benchmark_aggregates() -> None:
    h = _harness({"root_cause": "off-by-one range excludes n", "evidence": [{"file": "range_total.py"}]})
    cases = [_case(), _case().__class__(**{**_case().__dict__, "id": "second"})]
    repo_paths = {"off_by_one_sum": FIXTURE, "second": FIXTURE}
    report = await h.run_benchmark(cases, repo_paths)
    assert report.total == 2
    assert report.passed == 2
    assert report.failed == 0
    assert report.pass_rate == 1.0
    assert "target_file_rate" in report.metrics


async def test_run_benchmark_from_dataset() -> None:
    # FakeLLM can't know per-case answers; just assert it runs the sample dataset.
    h = _harness({"root_cause": "x", "evidence": []})
    report = await run_benchmark_from_dataset(h, DATASET)
    assert report.total >= 3
    assert report.passed + report.failed == report.total


async def test_store_eval_run_persists_metrics(db_session: AsyncSession) -> None:
    h = _harness({"root_cause": "off-by-one range excludes n", "evidence": [{"file": "range_total.py"}]})
    report = await h.run_benchmark([_case()], {"off_by_one_sum": FIXTURE})

    run = await store_eval_run(db_session, report, name="phase5-test", dataset_version="1.0", model="fake")
    assert run.id is not None
    assert run.total == 1
    assert run.passed == 1
    assert run.failed == 0
    assert run.pass_rate == 1.0
    assert run.metrics is not None
    assert run.results is not None

    # persisted in eval_runs
    rows = (await db_session.execute(select(EvalRun))).scalars().all()
    assert len(rows) == 1
    assert rows[0].name == "phase5-test"

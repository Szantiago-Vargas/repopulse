"""Dataset loading tests."""

from __future__ import annotations

import json
from pathlib import Path

from eval.dataset import load_benchmark_cases, resolve_repo_path

DATASET = Path(__file__).resolve().parents[1] / "eval" / "benchmark_cases.json"


def test_sample_benchmark_cases_present() -> None:
    assert DATASET.is_file()


def test_load_sample_dataset() -> None:
    cases = load_benchmark_cases(DATASET)
    assert len(cases) >= 3
    ids = {c.id for c in cases}
    assert {"off_by_one_sum", "null_deref_user", "wrong_operator_average"} <= ids
    for c in cases:
        assert c.bug_report
        assert c.expected_target_file
        assert c.expected_root_cause
        assert c.repo


def test_accepts_top_level_list(tmp_path: Path) -> None:
    p = tmp_path / "b.json"
    p.write_text(
        json.dumps(
            [{"id": "x", "bug_report": "b", "expected_target_file": "f", "expected_root_cause": "r", "repo": "."}]
        )
    )
    cases = load_benchmark_cases(p)
    assert cases[0].id == "x"


def test_resolve_repo_path_relative() -> None:
    cases = load_benchmark_cases(DATASET)
    c = next(c for c in cases if c.id == "off_by_one_sum")
    resolved = resolve_repo_path(c, DATASET)
    assert resolved.is_dir()
    assert (resolved / "range_total.py").is_file()

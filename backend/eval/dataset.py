"""Benchmark dataset loading + validation."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class EvalCase:
    """One known bug scenario."""

    id: str
    bug_report: str
    expected_target_file: str
    expected_root_cause: str
    repo: str  # local path or git URL; relative paths resolve against the dataset file
    description: str | None = None
    revision: str | None = None
    expected_patch_hints: list[str] = field(default_factory=list)
    language: str | None = None

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> EvalCase:
        return cls(
            id=str(d["id"]),
            bug_report=str(d["bug_report"]),
            expected_target_file=str(d["expected_target_file"]),
            expected_root_cause=str(d["expected_root_cause"]),
            repo=str(d["repo"]),
            description=d.get("description"),
            revision=d.get("revision"),
            expected_patch_hints=list(d.get("expected_patch_hints") or []),
            language=d.get("language"),
        )


def load_benchmark_cases(path: str | Path) -> list[EvalCase]:
    """Load `benchmark_cases.json`. Accepts a top-level list or `{"cases": [...]}`."""
    p = Path(path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    items = raw.get("cases", []) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise ValueError("benchmark_cases.json must be a list or {'cases': [...]}")
    return [EvalCase.from_dict(c) for c in items]


def resolve_repo_path(case: EvalCase, dataset_path: str | Path) -> Path:
    """Resolve `case.repo` relative to the dataset file location."""
    repo = Path(case.repo)
    if repo.is_absolute():
        return repo
    base = Path(dataset_path).resolve().parent
    return (base / repo).resolve()

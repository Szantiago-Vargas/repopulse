"""Deterministic scoring for evaluation cases.

Core `pass` metric: target file identified AND root cause identified.
No LLM-as-judge for the core metric; matchers are pluggable.
"""

from __future__ import annotations

import contextlib
import json
import re
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

_STOPWORDS = {
    "the",
    "a",
    "an",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "being",
    "to",
    "of",
    "in",
    "on",
    "at",
    "and",
    "or",
    "but",
    "if",
    "then",
    "else",
    "for",
    "with",
    "without",
    "when",
    "while",
    "that",
    "this",
    "it",
    "its",
    "as",
    "by",
    "from",
    "not",
    "no",
    "do",
    "does",
    "did",
    "can",
    "could",
    "should",
    "would",
    "will",
    "may",
    "might",
    "must",
    "have",
    "has",
    "had",
    "into",
    "than",
    "such",
    "via",
    "using",
    "use",
    "used",
    "due",
    "because",
}

_WORD_RE = re.compile(r"[a-z0-9_]+")


def normalize(text: str) -> str:
    """Lowercase, collapse whitespace."""
    return re.sub(r"\s+", " ", text.strip().lower())


def norm_path(path: str) -> str:
    """Normalize a repo-relative file path."""
    p = path.strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def keywords(text: str) -> set[str]:
    """Significant keywords (length>=3, non-stopword)."""
    return {w for w in _WORD_RE.findall(normalize(text)) if len(w) >= 3 and w not in _STOPWORDS}


@runtime_checkable
class RootCauseMatcher(Protocol):
    """Decides whether `actual` identifies `expected` root cause."""

    def matches(self, expected: str, actual: str) -> bool: ...


class SubstringRootCauseMatcher:
    """Normalized substring match in either direction."""

    def matches(self, expected: str, actual: str) -> bool:
        e, a = normalize(expected), normalize(actual)
        if not e:
            return False
        return e in a or a in e


class KeywordRootCauseMatcher:
    """Match if all expected keywords appear, or keyword recall >= threshold."""

    def __init__(self, threshold: float = 0.6) -> None:
        self.threshold = threshold

    def matches(self, expected: str, actual: str) -> bool:
        exp = keywords(expected)
        if not exp:
            return False
        act = keywords(actual)
        if not act:
            return False
        # substring phrase match also counts
        if normalize(expected) in normalize(actual):
            return True
        recall = len(exp & act) / len(exp)
        return recall >= self.threshold


DEFAULT_MATCHER: RootCauseMatcher = KeywordRootCauseMatcher()


def match_target_file(expected_target_file: str, candidate_files: list[str], *, blob: str = "") -> bool:
    """True if expected target file is among candidates or appears in `blob`."""
    want = norm_path(expected_target_file)
    if not want:
        return False
    want_base = want.rsplit("/", 1)[-1]
    for c in candidate_files:
        cn = norm_path(c)
        if cn in (want, want_base) or cn.endswith("/" + want) or cn.endswith("/" + want_base):
            return True
        # `file:line` form
        if cn.split(":", 1)[0].endswith(want):
            return True
    if blob:
        b = blob.replace("\\", "/")
        return want in b or want_base in b
    return False


def match_root_cause(expected: str, actual: str, matcher: RootCauseMatcher | None = None) -> bool:
    return (matcher or DEFAULT_MATCHER).matches(expected, actual)


@dataclass
class CaseScore:
    case_id: str
    target_file_identified: bool
    root_cause_identified: bool
    passed: bool
    expected_target_file: str
    expected_root_cause: str
    detail: dict[str, Any]


def _files_mentioned(answer: Any, events: list[Any]) -> list[str]:
    files: list[str] = []
    ev = getattr(answer, "evidence", None) or []
    for item in ev:
        if isinstance(item, dict):
            f = item.get("file") or item.get("file_path") or item.get("path")
            if f:
                files.append(str(f))
    for e in events:
        kind = getattr(e, "kind", "")
        data = getattr(e, "data", {}) or {}
        if kind == "tool_call" and data.get("name") == "read_file":
            args = data.get("arguments") or {}
            if args.get("file_path"):
                files.append(str(args["file_path"]))
        if kind == "tool_result":
            res = data.get("result") or {}
            if isinstance(res, dict) and res.get("file_path"):
                files.append(str(res["file_path"]))
    return files


def _answer_text(answer: Any) -> str:
    parts = [
        getattr(answer, "root_cause", None) or "",
        getattr(answer, "summary", None) or "",
        getattr(answer, "suggested_patch", None) or "",
        getattr(answer, "raw", None) or "",
    ]
    with contextlib.suppress(TypeError, ValueError):
        parts.append(json.dumps(getattr(answer, "evidence", []) or [], default=str))
    return "\n".join(p for p in parts if p)


@dataclass
class FinalAnswer:
    """Normalized final answer (from the agent's `final` event)."""

    root_cause: str | None = None
    suggested_patch: str | None = None
    summary: str | None = None
    evidence: list[dict[str, Any]] | None = None
    raw: str | None = None


def score_case(
    case_id: str,
    expected_target_file: str,
    expected_root_cause: str,
    answer: FinalAnswer,
    events: list[Any],
    matcher: RootCauseMatcher | None = None,
) -> CaseScore:
    """Score one case: target file identified + root cause identified."""
    files = _files_mentioned(answer, events)
    answer_text = _answer_text(answer)
    root_cause_text = answer.root_cause or answer_text

    target_file_identified = match_target_file(expected_target_file, files, blob=answer_text)
    root_cause_identified = match_root_cause(expected_root_cause, root_cause_text, matcher) or match_root_cause(
        expected_root_cause, answer_text, matcher
    )

    passed = target_file_identified and root_cause_identified
    return CaseScore(
        case_id=case_id,
        target_file_identified=target_file_identified,
        root_cause_identified=root_cause_identified,
        passed=passed,
        expected_target_file=expected_target_file,
        expected_root_cause=expected_root_cause,
        detail={"files_mentioned": files, "answer_text": answer_text[:2000]},
    )

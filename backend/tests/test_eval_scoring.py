"""Scoring tests."""

from __future__ import annotations

from eval.scoring import (
    FinalAnswer,
    KeywordRootCauseMatcher,
    SubstringRootCauseMatcher,
    match_root_cause,
    match_target_file,
    norm_path,
    score_case,
)


def test_norm_path() -> None:
    assert norm_path("./src/a.py") == "src/a.py"
    assert norm_path("src\\a.py") == "src/a.py"
    assert norm_path("/src/a.py") == "src/a.py"


def test_match_target_file() -> None:
    assert match_target_file("src/main.rs", ["src/main.rs"])
    assert match_target_file("main.rs", ["src/main.rs"])  # basename
    assert match_target_file("src/main.rs", ["./src/main.rs"])
    assert match_target_file("a.py", [], blob="found bug in a.py line 3")
    assert not match_target_file("a.py", ["b.py"], blob="nothing here")
    assert not match_target_file("", ["a.py"])


def test_substring_root_cause_matcher() -> None:
    m = SubstringRootCauseMatcher()
    assert m.matches("off by one", "the bug is off by one in range()")
    assert m.matches("range excludes n", "range excludes n")
    assert not m.matches("null pointer", "off by one")


def test_keyword_root_cause_matcher() -> None:
    m = KeywordRootCauseMatcher(threshold=0.6)
    assert m.matches("off-by-one range excludes n", "off by one: range excludes n, use n+1")
    assert m.matches("missing null check", "add a null check for None")
    assert not m.matches("sql injection", "off by one in loop")


def test_match_root_cause_default() -> None:
    assert match_root_cause("wrong operator multiplication", "uses multiplication instead of division; wrong operator")


def test_score_case_pass_and_fail() -> None:
    ans = FinalAnswer(
        root_cause="off-by-one: range excludes n", evidence=[{"file": "range_total.py"}], summary="", suggested_patch=""
    )
    ok = score_case("c1", "range_total.py", "off-by-one range excludes n", ans, [])
    assert ok.passed and ok.target_file_identified and ok.root_cause_identified

    bad = score_case("c1", "other.py", "sql injection", ans, [])
    assert not bad.passed
    assert not bad.target_file_identified
    assert not bad.root_cause_identified

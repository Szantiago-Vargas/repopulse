//! TDD tests for structural / regex / symbol search (`search`).

use std::fs;

use repopulse_indexer::pb::SearchMode;
use repopulse_indexer::search::{search_code, SearchOptions};

fn repo() -> tempfile::TempDir {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    fs::create_dir_all(root.join("src")).unwrap();
    fs::write(
        root.join("src/main.rs"),
        "fn main() {\n    let needle = 42;\n    println!(\"needle {}\", needle);\n}\n",
    )
    .unwrap();
    fs::write(root.join("src/lib.rs"), "pub fn needle() {}\n// Needle comment\n").unwrap();
    fs::write(root.join("README.md"), "This project finds a needle in code.\n").unwrap();
    fs::write(root.join(".gitignore"), "ignored.txt\n").unwrap();
    fs::write(root.join("ignored.txt"), "needle in ignored file\n").unwrap();
    tmp
}

#[test]
fn substring_search_finds_matches_with_line_and_column() {
    let tmp = repo();
    let out = search_code(tmp.path(), "needle", SearchMode::Substring, &SearchOptions::default()).unwrap();

    assert!(out.total_matches >= 4);
    let m = &out.matches[0];
    assert!(m.line >= 1 && m.column >= 1);
    assert!(m.line_text.contains("needle") || m.line_text.contains("Needle") || m.line_text.contains("needle"));
    // ignored file honored
    assert!(out.matches.iter().all(|m| m.file_path != "ignored.txt"));
}

#[test]
fn substring_search_is_case_sensitive_by_default() {
    let tmp = repo();
    let sensitive = search_code(tmp.path(), "Needle", SearchMode::Substring, &SearchOptions::default()).unwrap();
    let insensitive = search_code(
        tmp.path(),
        "Needle",
        SearchMode::Substring,
        &SearchOptions { case_sensitive: false, ..SearchOptions::default() },
    )
    .unwrap();
    assert!(insensitive.total_matches > sensitive.total_matches);
}

#[test]
fn regex_search_mode() {
    let tmp = repo();
    // match `needle` followed by `(` or ` ` etc; use a regex
    let out = search_code(tmp.path(), r"needle\s*\(", SearchMode::Regex, &SearchOptions::default()).unwrap();
    assert!(out.total_matches >= 1);
    assert!(out.matches.iter().any(|m| m.file_path == "src/lib.rs"));
}

#[test]
fn invalid_regex_is_an_error() {
    let tmp = repo();
    let res = search_code(tmp.path(), "([unclosed", SearchMode::Regex, &SearchOptions::default());
    assert!(res.is_err());
}

#[test]
fn symbol_search_mode_finds_definitions() {
    let tmp = repo();
    let out = search_code(tmp.path(), "needle", SearchMode::Symbol, &SearchOptions::default()).unwrap();
    // `pub fn needle() {}` in src/lib.rs is a symbol definition
    assert!(out.matches.iter().any(|m| m.file_path == "src/lib.rs" && m.kind == "function"));
    // plain string occurrences in main.rs are NOT symbol definitions
    assert!(out.matches.iter().all(|m| m.kind != "block"));
}

#[test]
fn max_results_truncates_but_total_counts_all() {
    let tmp = repo();
    let out = search_code(
        tmp.path(),
        "needle",
        SearchMode::Substring,
        &SearchOptions { max_results: 1, ..SearchOptions::default() },
    )
    .unwrap();
    assert_eq!(out.matches.len(), 1);
    assert!(out.total_matches >= 1);
    assert!(out.truncated);
}

#[test]
fn language_filter() {
    let tmp = repo();
    let out = search_code(
        tmp.path(),
        "needle",
        SearchMode::Substring,
        &SearchOptions { language: Some("rust".to_string()), ..SearchOptions::default() },
    )
    .unwrap();
    assert!(!out.matches.is_empty());
    assert!(out.matches.iter().all(|m| m.file_path.ends_with(".rs")));
}

#[test]
fn path_filter() {
    let tmp = repo();
    let out = search_code(
        tmp.path(),
        "needle",
        SearchMode::Substring,
        &SearchOptions { path_filter: Some("src/".to_string()), ..SearchOptions::default() },
    )
    .unwrap();
    assert!(!out.matches.is_empty());
    assert!(out.matches.iter().all(|m| m.file_path.starts_with("src/")));
}

#[test]
fn empty_query_returns_no_matches() {
    let tmp = repo();
    let out = search_code(tmp.path(), "", SearchMode::Substring, &SearchOptions::default()).unwrap();
    assert_eq!(out.total_matches, 0);
    assert!(out.matches.is_empty());
}

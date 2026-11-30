//! TDD tests for safe file reading (`read` + `paths`).

use std::fs;

use repopulse_indexer::paths::{repo_relative, safe_resolve, PathError};
use repopulse_indexer::read::read_file;

fn repo() -> tempfile::TempDir {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    fs::create_dir_all(root.join("src")).unwrap();
    fs::write(root.join("src/lib.rs"), "line1\nline2\nline3\nline4\nline5\n").unwrap();
    fs::write(root.join("README.md"), "# Title\n\nbody\n").unwrap();
    tmp
}

#[test]
fn reads_entire_file_with_totals() {
    let tmp = repo();
    let r = read_file(tmp.path(), "src/lib.rs", 0, 0, 0).unwrap();
    assert_eq!(r.total_lines, 5);
    assert_eq!(r.start_line, 1);
    assert_eq!(r.end_line, 5);
    assert!(r.content.contains("line1"));
    assert!(r.content.contains("line5"));
    assert!(!r.truncated);
    assert_eq!(r.language.as_deref(), Some("rust"));
}

#[test]
fn reads_a_line_range() {
    let tmp = repo();
    let r = read_file(tmp.path(), "src/lib.rs", 2, 4, 0).unwrap();
    assert_eq!(r.start_line, 2);
    assert_eq!(r.end_line, 4);
    assert_eq!(r.content, "line2\nline3\nline4");
    assert_eq!(r.total_lines, 5);
}

#[test]
fn end_line_beyond_eof_is_clamped() {
    let tmp = repo();
    let r = read_file(tmp.path(), "src/lib.rs", 4, 999, 0).unwrap();
    assert_eq!(r.start_line, 4);
    assert_eq!(r.end_line, 5);
}

#[test]
fn max_bytes_truncates_content() {
    let tmp = repo();
    let r = read_file(tmp.path(), "src/lib.rs", 0, 0, 5).unwrap();
    assert!(r.content.len() <= 5);
    assert!(r.truncated);
}

#[test]
fn rejects_parent_dir_escape() {
    let tmp = repo();
    let err = safe_resolve(tmp.path(), "../secret.txt").unwrap_err();
    assert!(matches!(err, PathError::Escape(_)));
    let err2 = read_file(tmp.path(), "../../etc/passwd", 0, 0, 0).unwrap_err();
    assert!(matches!(err2, PathError::Escape(_)));
}

#[test]
fn rejects_absolute_paths() {
    let tmp = repo();
    let err = safe_resolve(tmp.path(), "/etc/passwd").unwrap_err();
    assert!(matches!(err, PathError::Absolute(_)));
}

#[test]
fn rejects_nested_parent_escape() {
    let tmp = repo();
    // `src/../..` escapes root
    let err = safe_resolve(tmp.path(), "src/../..").unwrap_err();
    assert!(matches!(err, PathError::Escape(_)));
}

#[test]
fn allows_internal_dot_and_dotdot_that_stay_inside() {
    let tmp = repo();
    // `src/../README.md` stays inside root
    let p = safe_resolve(tmp.path(), "src/../README.md").unwrap();
    assert!(p.ends_with("README.md"));
}

#[test]
fn missing_file_is_not_found() {
    let tmp = repo();
    let err = read_file(tmp.path(), "nope.txt", 0, 0, 0).unwrap_err();
    assert!(matches!(err, PathError::NotFound(_)));
}

#[cfg(unix)]
#[test]
fn rejects_symlink_escape() {
    let tmp = repo();
    let outside = tempfile::tempdir().unwrap();
    let secret = outside.path().join("secret.txt");
    fs::write(&secret, "top secret").unwrap();
    std::os::unix::fs::symlink(&secret, tmp.path().join("link.txt")).unwrap();

    let err = safe_resolve(tmp.path(), "link.txt").unwrap_err();
    assert!(matches!(err, PathError::Escape(_)));
}

#[test]
fn repo_relative_renders_slashes() {
    let tmp = repo();
    let rel = repo_relative(tmp.path(), &tmp.path().join("src").join("lib.rs"));
    assert_eq!(rel, "src/lib.rs");
}

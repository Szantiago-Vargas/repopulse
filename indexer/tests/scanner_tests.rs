//! TDD tests for repository scanning (`scanner`).

use std::fs;

use repopulse_indexer::scanner::{detect_language, is_binary, scan_repo, ScannerOptions};

fn write(path: &std::path::Path, contents: &[u8]) {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).unwrap();
    }
    fs::write(path, contents).unwrap();
}

#[test]
fn scans_text_files_sorted_by_repo_relative_path() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    write(&root.join("src/main.rs"), b"fn main() {}\n");
    write(&root.join("src/lib.rs"), b"pub fn x() {}\n");
    write(&root.join("README.md"), b"# hi\n");
    write(&root.join("a/z.txt"), b"hello\n");

    let files = scan_repo(root, &ScannerOptions::default()).unwrap();
    let rels: Vec<_> = files.iter().map(|f| f.rel_path.as_str()).collect();

    // sorted, repo-relative, '/' separators
    assert!(rels.contains(&"src/main.rs"));
    assert!(rels.contains(&"src/lib.rs"));
    assert!(rels.contains(&"README.md"));
    assert!(rels.contains(&"a/z.txt"));
    let mut sorted = rels.clone();
    sorted.sort_unstable();
    assert_eq!(rels, sorted);
}

#[test]
fn always_skips_dot_git_directory() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    write(&root.join("keep.txt"), b"x");
    write(&root.join(".git/config"), b"[core]\n");
    write(&root.join(".git/objects/aa/bb"), b"blob");

    let files = scan_repo(root, &ScannerOptions::default()).unwrap();
    assert!(files.iter().all(|f| !f.rel_path.starts_with(".git")));
    assert_eq!(files.len(), 1);
}

#[test]
fn honors_gitignore_when_respect_gitignore_is_true() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    write(&root.join(".gitignore"), b"ignored.txt\nbuild/\n*.log\n");
    write(&root.join("keep.txt"), b"keep");
    write(&root.join("ignored.txt"), b"nope");
    write(&root.join("build/output.txt"), b"nope");
    write(&root.join("debug.log"), b"nope");

    let opts = ScannerOptions { respect_gitignore: true, ..ScannerOptions::default() };
    let files = scan_repo(root, &opts).unwrap();
    let rels: Vec<_> = files.iter().map(|f| f.rel_path.as_str()).collect();

    assert!(rels.contains(&"keep.txt"));
    assert!(!rels.iter().any(|r| r.contains("ignored.txt")));
    assert!(!rels.iter().any(|r| r.starts_with("build/")));
    assert!(!rels.iter().any(|r| r.ends_with(".log")));
}

#[test]
fn can_disable_gitignore() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    write(&root.join(".gitignore"), b"ignored.txt\n");
    write(&root.join("ignored.txt"), b"nope");
    write(&root.join("keep.txt"), b"keep");

    let opts = ScannerOptions { respect_gitignore: false, skip_hidden: false, ..ScannerOptions::default() };
    let files = scan_repo(root, &opts).unwrap();
    let rels: Vec<_> = files.iter().map(|f| f.rel_path.as_str()).collect();
    assert!(rels.contains(&"ignored.txt"));
}

#[test]
fn skips_binary_files_when_requested() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    write(&root.join("text.txt"), b"plain text\n");
    write(&root.join("blob.bin"), &[0u8, 159, 146, 150, 0, 1, 2, 3]);

    let opts = ScannerOptions { skip_binary: true, ..ScannerOptions::default() };
    let files = scan_repo(root, &opts).unwrap();
    assert!(files.iter().all(|f| !f.is_binary));
    assert!(files.iter().any(|f| f.rel_path == "text.txt"));
    assert!(!files.iter().any(|f| f.rel_path == "blob.bin"));
}

#[test]
fn skips_oversized_files() {
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    write(&root.join("small.txt"), b"hi");
    write(&root.join("big.txt"), vec![b'a'; 4096].as_slice());

    let opts = ScannerOptions { max_file_size_bytes: 1024, ..ScannerOptions::default() };
    let files = scan_repo(root, &opts).unwrap();
    assert!(files.iter().any(|f| f.rel_path == "small.txt"));
    assert!(!files.iter().any(|f| f.rel_path == "big.txt"));
}

#[test]
fn detects_language_by_extension() {
    assert_eq!(detect_language(std::path::Path::new("a.rs")).as_deref(), Some("rust"));
    assert_eq!(detect_language(std::path::Path::new("a.py")).as_deref(), Some("python"));
    assert_eq!(detect_language(std::path::Path::new("a.ts")).as_deref(), Some("typescript"));
    assert_eq!(detect_language(std::path::Path::new("a.tsx")).as_deref(), Some("typescript"));
    assert_eq!(detect_language(std::path::Path::new("a.js")).as_deref(), Some("javascript"));
    assert_eq!(detect_language(std::path::Path::new("a.md")).as_deref(), Some("markdown"));
    assert_eq!(detect_language(std::path::Path::new("a.unknownext")).is_none(), true);
}

#[test]
fn binary_detection() {
    assert!(!is_binary(b"plain ascii text\n"));
    assert!(!is_binary("héllo wörld".as_bytes())); // valid UTF-8, no NUL
    assert!(is_binary(&[b'a', 0, b'b'])); // NUL byte
    assert!(is_binary(&[0xff, 0xfe, 0x00])); // invalid UTF-8
}

#[test]
fn invalid_root_is_an_error() {
    let opts = ScannerOptions::default();
    let res = scan_repo(std::path::Path::new("/definitely/not/a/real/dir-xyz"), &opts);
    assert!(res.is_err());
}

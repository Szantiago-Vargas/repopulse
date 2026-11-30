//! TDD tests for chunking with line numbers (`chunker`).

use repopulse_indexer::chunker::{chunk_by_lines, chunk_source, DEFAULT_CHUNK_LINES};

const TEN_LINES: &str = "l1\nl2\nl3\nl4\nl5\nl6\nl7\nl8\nl9\nl10";

#[test]
fn splits_into_fixed_line_blocks_with_accurate_ranges() {
    let chunks = chunk_by_lines(TEN_LINES, 4, "f.txt", None);
    assert_eq!(chunks.len(), 3);

    assert_eq!(chunks[0].start_line, 1);
    assert_eq!(chunks[0].end_line, 4);
    assert_eq!(chunks[0].content, "l1\nl2\nl3\nl4");

    assert_eq!(chunks[1].start_line, 5);
    assert_eq!(chunks[1].end_line, 8);
    assert_eq!(chunks[1].content, "l5\nl6\nl7\nl8");

    assert_eq!(chunks[2].start_line, 9);
    assert_eq!(chunks[2].end_line, 10);
    assert_eq!(chunks[2].content, "l9\nl10");

    assert!(chunks.iter().all(|c| c.kind == "block"));
    assert!(chunks.iter().all(|c| c.file_path == "f.txt"));
}

#[test]
fn chunk_lines_zero_uses_default() {
    let src = (1..=200).map(|n| format!("line{n}")).collect::<Vec<_>>().join("\n");
    let chunks = chunk_by_lines(&src, 0, "f", None);
    assert!(chunks.len() >= 200 / DEFAULT_CHUNK_LINES);
    assert_eq!(chunks[0].end_line, DEFAULT_CHUNK_LINES as u32);
}

#[test]
fn empty_source_yields_no_chunks() {
    assert!(chunk_by_lines("", 10, "f", None).is_empty());
    assert!(chunk_by_lines("\n\n\n", 10, "f", None).is_empty());
}

#[test]
fn trailing_newline_does_not_create_empty_chunk() {
    let chunks = chunk_by_lines("a\nb\n", 10, "f", None);
    assert_eq!(chunks.len(), 1);
    assert_eq!(chunks[0].start_line, 1);
    assert_eq!(chunks[0].end_line, 2);
    assert_eq!(chunks[0].content, "a\nb");
}

#[test]
fn chunk_source_extracts_rust_function_with_line_numbers() {
    let src = "// header\n\npub fn add(a: i32, b: i32) -> i32 {\n    a + b\n}\n\nfn main() {\n    println!(\"{}\", add(1, 2));\n}\n";
    let chunks = chunk_source("main.rs", Some("rust"), src, 0);

    let add = chunks.iter().find(|c| c.name.as_deref() == Some("add")).expect("add chunk");
    assert_eq!(add.kind, "function");
    assert_eq!(add.start_line, 3); // line 3: `pub fn add...`
    assert_eq!(add.end_line, 5); // closing brace on line 5
    assert!(add.content.contains("a + b"));
    assert_eq!(add.language.as_deref(), Some("rust"));

    let main = chunks.iter().find(|c| c.name.as_deref() == Some("main")).expect("main chunk");
    assert_eq!(main.start_line, 7);
    assert_eq!(main.end_line, 9);
}

#[test]
fn chunk_source_extracts_python_function_and_class() {
    let src = "class Greeter:\n    def hello(self):\n        return 'hi'\n\ndef top():\n    return 1\n";
    let chunks = chunk_source("g.py", Some("python"), src, 0);

    let cls = chunks.iter().find(|c| c.name.as_deref() == Some("Greeter")).expect("class");
    assert_eq!(cls.kind, "class");
    assert_eq!(cls.start_line, 1);

    let top = chunks.iter().find(|c| c.name.as_deref() == Some("top")).expect("top fn");
    assert_eq!(top.kind, "function");
    assert!(top.start_line >= 4);
}

#[test]
fn chunk_source_falls_back_to_blocks_for_plain_text() {
    let chunks = chunk_source("notes.txt", None, TEN_LINES, 4);
    assert!(!chunks.is_empty());
    assert!(chunks.iter().all(|c| c.kind == "block"));
    assert_eq!(chunks[0].start_line, 1);
    assert_eq!(chunks[0].end_line, 4);
}

#[test]
fn line_numbers_are_one_based_and_inclusive() {
    let chunks = chunk_by_lines(TEN_LINES, 3, "f", None);
    assert_eq!(chunks[0].start_line, 1);
    assert_eq!(chunks[0].end_line, 3);
    assert_eq!(chunks.last().unwrap().end_line, 10);
}

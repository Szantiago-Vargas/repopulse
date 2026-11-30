//! TDD tests for symbol extraction & matching (`symbol`).

use repopulse_indexer::symbol::{extract_symbols, match_symbols};

#[test]
fn extracts_rust_symbols_with_ranges() {
    let src = "\
pub fn add(a: i32, b: i32) -> i32 {
    a + b
}

pub struct Point {
    x: i32,
    y: i32,
}

pub enum Color {
    Red,
    Green,
}

pub trait Shape {
    fn area(&self) -> f64;
}

impl Point {
    fn norm(&self) -> i32 {
        self.x * self.x + self.y * self.y
    }
}
";
    let syms = extract_symbols(Some("rust"), src);
    let names: Vec<_> = syms.iter().map(|s| (s.name.as_str(), s.kind.as_str())).collect();

    assert!(names.contains(&("add", "function")));
    assert!(names.contains(&("Point", "struct")));
    assert!(names.contains(&("Color", "enum")));
    assert!(names.contains(&("Shape", "trait")));
    assert!(names.contains(&("area", "method"))); // trait method
    assert!(names.contains(&("norm", "method"))); // impl method

    let add = syms.iter().find(|s| s.name == "add").unwrap();
    assert_eq!(add.start_line, 1);
    assert_eq!(add.end_line, 3);

    let norm = syms.iter().find(|s| s.name == "norm").unwrap();
    assert!(norm.symbol.contains("Point")); // qualified as Point::norm
}

#[test]
fn extracts_python_symbols_with_indentation_ranges() {
    let src = "\
class Greeter:
    def hello(self):
        return 'hi'

def top():
    return 1
";
    let syms = extract_symbols(Some("python"), src);

    let cls = syms.iter().find(|s| s.name == "Greeter").unwrap();
    assert_eq!(cls.kind, "class");
    assert_eq!(cls.start_line, 1);
    assert!(cls.end_line >= 2); // covers body

    let hello = syms.iter().find(|s| s.name == "hello").unwrap();
    assert_eq!(hello.kind, "method");
    assert_eq!(hello.start_line, 2);

    let top = syms.iter().find(|s| s.name == "top").unwrap();
    assert_eq!(top.kind, "function");
}

#[test]
fn extracts_typescript_and_javascript_symbols() {
    let src = "\
export class Service {}
export function run() {}
export const helper = () => {};
export interface Shape { area(): number }
export type Name = string;
";
    let syms = extract_symbols(Some("typescript"), src);
    let names: Vec<_> = syms.iter().map(|s| s.name.as_str()).collect();
    assert!(names.contains(&"Service"));
    assert!(names.contains(&"run"));
    assert!(names.contains(&"helper"));
    assert!(names.contains(&"Shape"));
    assert!(names.contains(&"Name"));
}

#[test]
fn match_symbols_substring_and_case() {
    let src = "fn read_file() {}\nfn read_line() {}\nfn WriteFile() {}\n";
    let syms = extract_symbols(Some("rust"), src);

    let hits = match_symbols(&syms, "read", true);
    assert_eq!(hits.len(), 2);

    let case_insensitive = match_symbols(&syms, "write", false);
    assert_eq!(case_insensitive.len(), 1); // WriteFile
    assert_eq!(match_symbols(&syms, "WRITE", true).len(), 0);
}

#[test]
fn unknown_language_yields_no_symbols() {
    assert!(extract_symbols(None, "fn x() {}").is_empty());
    assert!(extract_symbols(Some("not-a-language"), "fn x() {}").is_empty());
}

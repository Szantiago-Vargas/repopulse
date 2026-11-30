//! Symbol extraction and symbol search.
//!
//! Regex/heuristic based (no external parser). Supports a pragmatic set of
//! languages; always yields accurate 1-based line ranges.

/// A discovered symbol definition.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Symbol {
    /// Symbol name.
    pub name: String,
    /// Kind: `function`, `method`, `class`, `struct`, `enum`, `trait`, `impl`, ...
    pub kind: String,
    /// Fully-qualified symbol (best effort), e.g. `Foo::bar`.
    pub symbol: String,
    /// Repository-relative file path (empty for pure `extract_symbols`).
    pub file_path: String,
    /// 1-based inclusive start line.
    pub start_line: u32,
    /// 1-based inclusive end line.
    pub end_line: u32,
}

/// Raw symbol before range computation.
struct Raw {
    name: String,
    kind: String,
    start_idx: usize, // 0-based line
    parent: Option<String>,
}

/// Extract symbol definitions from `source`.
#[must_use]
pub fn extract_symbols(language: Option<&str>, source: &str) -> Vec<Symbol> {
    let lang = language.unwrap_or("").to_ascii_lowercase();
    let lines: Vec<&str> = source.lines().collect();

    let raws: Vec<Raw> = match lang.as_str() {
        "rust" => rust_raws(&lines),
        "python" => python_raws(&lines),
        "typescript" | "javascript" => ts_raws(&lines),
        "go" => go_raws(&lines),
        "java" | "csharp" | "kotlin" | "scala" => java_raws(&lines),
        "c" | "cpp" => c_raws(&lines),
        _ => Vec::new(),
    };

    // Container ranges (impl/trait/class) for method qualification.
    // We compute ends first for all, then qualify.
    let mut syms: Vec<Symbol> = Vec::with_capacity(raws.len());

    // Precompute container ranges.
    let mut containers: Vec<(usize, usize, String)> = Vec::new(); // (start_idx,end_idx,name)

    for raw in &raws {
        let end_idx = if matches!(lang.as_str(), "python") {
            python_block_end(&lines, raw.start_idx, indent_of(lines[raw.start_idx]))
        } else {
            brace_block_end(&lines, raw.start_idx)
        };
        let symbol = match &raw.parent {
            Some(p) => format!("{p}::{}", raw.name),
            None => raw.name.clone(),
        };
        syms.push(Symbol {
            name: raw.name.clone(),
            kind: raw.kind.clone(),
            symbol,
            file_path: String::new(),
            start_line: (raw.start_idx + 1) as u32,
            end_line: (end_idx + 1) as u32,
        });
        if matches!(raw.kind.as_str(), "impl" | "trait" | "class" | "struct" | "enum") {
            containers.push((raw.start_idx, end_idx, raw.name.clone()));
        }
    }

    // Re-qualify functions nested inside containers as methods.
    let mut result: Vec<Symbol> = Vec::with_capacity(syms.len());
    for mut s in syms {
        if s.kind == "function" {
            let start_idx = s.start_line.saturating_sub(1) as usize;
            // innermost container strictly containing this symbol
            let parent = containers
                .iter()
                .filter(|(cs, ce, _)| *cs < start_idx && start_idx <= *ce)
                .max_by_key(|(cs, _, _)| *cs)
                .map(|(_, _, name)| name.clone());
            if let Some(cname) = parent {
                s.kind = "method".to_string();
                s.symbol = format!("{cname}::{}", s.name);
            }
        }
        result.push(s);
    }

    result
}

/// Return symbols whose `name` or `symbol` matches `query`.
///
/// `case_sensitive` controls matching. `query` is a plain substring.
#[must_use]
pub fn match_symbols<'a>(symbols: &'a [Symbol], query: &str, case_sensitive: bool) -> Vec<&'a Symbol> {
    let needle = if case_sensitive { query.to_string() } else { query.to_ascii_lowercase() };
    symbols
        .iter()
        .filter(|s| {
            let name = if case_sensitive { s.name.clone() } else { s.name.to_ascii_lowercase() };
            let sym = if case_sensitive { s.symbol.clone() } else { s.symbol.to_ascii_lowercase() };
            name.contains(&needle) || sym.contains(&needle)
        })
        .collect()
}

// ---------------------------------------------------------------------------
// Range helpers
// ---------------------------------------------------------------------------

fn indent_of(line: &str) -> usize {
    line.chars().take_while(|c| *c == ' ' || *c == '\t').map(|c| if c == '\t' { 4 } else { 1 }).sum()
}

/// Find end line (0-based) of a brace-delimited block starting at `start_idx`.
fn brace_block_end(lines: &[&str], start_idx: usize) -> usize {
    let mut depth: i32 = 0;
    let mut started = false;
    for (i, line) in lines.iter().enumerate().skip(start_idx) {
        for ch in strip_strings(line).chars() {
            match ch {
                '{' => {
                    depth += 1;
                    started = true;
                }
                '}' => {
                    depth -= 1;
                    if started && depth <= 0 {
                        return i;
                    }
                }
                _ => {}
            }
        }
        // No braces at all on a single-line item (e.g. `struct X;`, `type`, trait method).
        if !started && i == start_idx && !line.contains('{') {
            // Look ahead a little in case `{` is on the next line.
            let next_has_brace = lines.get(start_idx + 1).map(|l| l.contains('{')).unwrap_or(false);
            if !next_has_brace {
                return start_idx;
            }
        }
    }
    if started {
        lines.len().saturating_sub(1)
    } else {
        start_idx
    }
}

/// Very small string/comment stripper to reduce brace false-positives.
fn strip_strings(line: &str) -> String {
    let mut out = String::with_capacity(line.len());
    let mut in_str: Option<char> = None;
    let mut prev = '\0';
    for ch in line.chars() {
        match in_str {
            Some(q) => {
                if ch == q && prev != '\\' {
                    in_str = None;
                }
            }
            None => match ch {
                '"' | '\'' => in_str = Some(ch),
                _ => out.push(ch),
            },
        }
        prev = ch;
    }
    out
}

fn python_block_end(lines: &[&str], start_idx: usize, base_indent: usize) -> usize {
    let mut end = start_idx;
    let mut i = start_idx + 1;
    while i < lines.len() {
        let line = lines[i];
        if line.trim().is_empty() {
            i += 1;
            continue;
        }
        let ind = indent_of(line);
        if ind <= base_indent {
            break;
        }
        end = i;
        i += 1;
    }
    end
}

// ---------------------------------------------------------------------------
// Language-specific extraction
// ---------------------------------------------------------------------------

fn rust_raws(lines: &[&str]) -> Vec<Raw> {
    let fn_re = regex::Regex::new(
        r#"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:extern\s+(?:"[^"]*"\s+)?)?fn\s+([A-Za-z_][A-Za-z0-9_]*)"#,
    )
    .unwrap();
    let struct_re = regex::Regex::new(r"^\s*(?:pub(?:\([^)]*\))?\s+)?struct\s+([A-Za-z_][A-Za-z0-9_]*)").unwrap();
    let enum_re = regex::Regex::new(r"^\s*(?:pub(?:\([^)]*\))?\s+)?enum\s+([A-Za-z_][A-Za-z0-9_]*)").unwrap();
    let trait_re = regex::Regex::new(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:unsafe\s+)?trait\s+([A-Za-z_][A-Za-z0-9_]*)").unwrap();
    let impl_re = regex::Regex::new(
        r"^\s*(?:unsafe\s+)?impl(?:<[^>]*>)?\s+(?:([A-Za-z_][A-Za-z0-9_]*)\s+for\s+)?([A-Za-z_][A-Za-z0-9_]*)",
    )
    .unwrap();
    let mod_re = regex::Regex::new(r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)").unwrap();
    let type_re = regex::Regex::new(r"^\s*(?:pub(?:\([^)]*\))?\s+)?type\s+([A-Za-z_][A-Za-z0-9_]*)").unwrap();

    let mut out = Vec::new();
    for (i, line) in lines.iter().enumerate() {
        if let Some(c) = fn_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "function".into(), start_idx: i, parent: None });
        } else if let Some(c) = struct_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "struct".into(), start_idx: i, parent: None });
        } else if let Some(c) = enum_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "enum".into(), start_idx: i, parent: None });
        } else if let Some(c) = trait_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "trait".into(), start_idx: i, parent: None });
        } else if let Some(c) = impl_re.captures(line) {
            // `impl Foo` or `impl Bar for Foo` -> name = type we impl for (c2)
            let name = c.get(2).map(|m| m.as_str()).unwrap_or("").to_string();
            out.push(Raw { name, kind: "impl".into(), start_idx: i, parent: None });
        } else if let Some(c) = mod_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "module".into(), start_idx: i, parent: None });
        } else if let Some(c) = type_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "type".into(), start_idx: i, parent: None });
        }
    }
    out
}

fn python_raws(lines: &[&str]) -> Vec<Raw> {
    let class_re = regex::Regex::new(r"^\s*class\s+(\w+)").unwrap();
    let def_re = regex::Regex::new(r"^\s*(?:async\s+)?def\s+(\w+)").unwrap();

    // First pass: collect classes with ranges to know method context.
    let mut classes: Vec<(usize, usize, String)> = Vec::new();
    for (i, line) in lines.iter().enumerate() {
        if let Some(c) = class_re.captures(line) {
            let end = python_block_end(lines, i, indent_of(line));
            classes.push((i, end, c[1].to_string()));
        }
    }

    let mut out = Vec::new();
    for (i, line) in lines.iter().enumerate() {
        if let Some(c) = class_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "class".into(), start_idx: i, parent: None });
        } else if let Some(c) = def_re.captures(line) {
            // method if inside a class and indented
            let ind = indent_of(line);
            let in_class = classes.iter().any(|(cs, ce, _)| *cs < i && i <= *ce);
            let kind = if in_class && ind > 0 { "method" } else { "function" };
            let parent = classes.iter().find(|(cs, ce, _)| *cs < i && i <= *ce).map(|(_, _, n)| n.clone());
            out.push(Raw { name: c[1].to_string(), kind: kind.into(), start_idx: i, parent });
        }
    }
    out
}

fn ts_raws(lines: &[&str]) -> Vec<Raw> {
    let class_re = regex::Regex::new(r"\bclass\s+([A-Za-z_$][A-Za-z0-9_$]*)").unwrap();
    let fn_re = regex::Regex::new(r"\b(?:async\s+)?function\s*\*?\s*([A-Za-z_$][A-Za-z0-9_$]*)").unwrap();
    let arrow_re = regex::Regex::new(r"\b(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][A-Za-z0-9_$]*)\s*=>").unwrap();
    let iface_re = regex::Regex::new(r"\binterface\s+([A-Za-z_$][A-Za-z0-9_$]*)").unwrap();
    let type_re = regex::Regex::new(r"\btype\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=").unwrap();
    let enum_re = regex::Regex::new(r"\benum\s+([A-Za-z_$][A-Za-z0-9_$]*)").unwrap();

    let mut out = Vec::new();
    for (i, line) in lines.iter().enumerate() {
        if let Some(c) = class_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "class".into(), start_idx: i, parent: None });
        } else if let Some(c) = fn_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "function".into(), start_idx: i, parent: None });
        } else if let Some(c) = arrow_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "function".into(), start_idx: i, parent: None });
        } else if let Some(c) = iface_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "interface".into(), start_idx: i, parent: None });
        } else if let Some(c) = type_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "type".into(), start_idx: i, parent: None });
        } else if let Some(c) = enum_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "enum".into(), start_idx: i, parent: None });
        }
    }
    out
}

fn go_raws(lines: &[&str]) -> Vec<Raw> {
    let fn_re = regex::Regex::new(r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_][A-Za-z0-9_]*)").unwrap();
    let type_re = regex::Regex::new(r"^type\s+([A-Za-z_][A-Za-z0-9_]*)").unwrap();
    let mut out = Vec::new();
    for (i, line) in lines.iter().enumerate() {
        if let Some(c) = fn_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "function".into(), start_idx: i, parent: None });
        } else if let Some(c) = type_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "type".into(), start_idx: i, parent: None });
        }
    }
    out
}

fn java_raws(lines: &[&str]) -> Vec<Raw> {
    let class_re = regex::Regex::new(r"\b(?:class|interface|enum|record)\s+([A-Za-z_][A-Za-z0-9_]*)").unwrap();
    let mut out = Vec::new();
    for (i, line) in lines.iter().enumerate() {
        if let Some(c) = class_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "class".into(), start_idx: i, parent: None });
        }
    }
    out
}

fn c_raws(lines: &[&str]) -> Vec<Raw> {
    let class_re = regex::Regex::new(r"\b(?:class|struct|enum|union)\s+([A-Za-z_][A-Za-z0-9_]*)").unwrap();
    let mut out = Vec::new();
    for (i, line) in lines.iter().enumerate() {
        if let Some(c) = class_re.captures(line) {
            out.push(Raw { name: c[1].to_string(), kind: "class".into(), start_idx: i, parent: None });
        }
    }
    out
}

//! Code chunking with accurate 1-based line numbers.

use crate::symbol::extract_symbols;

/// Default number of lines per block chunk for non-symbol chunks.
pub const DEFAULT_CHUNK_LINES: usize = 80;

/// A code chunk with 1-based inclusive line range.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Chunk {
    /// Repository-relative file path.
    pub file_path: String,
    /// Detected language, if any.
    pub language: Option<String>,
    /// Chunk kind: `function`, `method`, `class`, `struct`, `block`, ...
    pub kind: String,
    /// Symbol name, if known.
    pub name: Option<String>,
    /// Fully-qualified symbol, if known.
    pub symbol: Option<String>,
    /// 1-based inclusive start line.
    pub start_line: u32,
    /// 1-based inclusive end line.
    pub end_line: u32,
    /// Chunk text.
    pub content: String,
}

/// Split `source` into fixed-size line blocks of `chunk_lines` lines.
///
/// Produces accurate 1-based `start_line`/`end_line`. `chunk_lines` of 0 uses
/// [`DEFAULT_CHUNK_LINES`]. Empty / blank-only source yields no chunks.
#[must_use]
pub fn chunk_by_lines(
    source: &str,
    chunk_lines: usize,
    file_path: &str,
    language: Option<&str>,
) -> Vec<Chunk> {
    if source.trim().is_empty() {
        return Vec::new();
    }

    let lines: Vec<&str> = source.lines().collect();
    let n = if chunk_lines == 0 { DEFAULT_CHUNK_LINES } else { chunk_lines };
    let n = n.max(1);
    let lang = language.map(|s| s.to_string());

    let mut out = Vec::new();
    let mut start = 0usize;
    while start < lines.len() {
        let end = (start + n).min(lines.len());
        let content = lines[start..end].join("\n");
        if !content.trim().is_empty() {
            out.push(Chunk {
                file_path: file_path.to_string(),
                language: lang.clone(),
                kind: "block".to_string(),
                name: None,
                symbol: None,
                start_line: (start + 1) as u32,
                end_line: end as u32,
                content,
            });
        }
        start = end;
    }
    out
}

/// Extract chunks from source code.
///
/// Prefers one chunk per detected symbol (function/method/class/...); falls
/// back to fixed-size line blocks when no symbols are found. Symbol chunks
/// carry accurate line ranges. `max_chunk_lines` caps block size for
/// non-symbol chunks (0 = [`DEFAULT_CHUNK_LINES`]).
#[must_use]
pub fn chunk_source(
    file_path: &str,
    language: Option<&str>,
    source: &str,
    max_chunk_lines: usize,
) -> Vec<Chunk> {
    if source.trim().is_empty() {
        return Vec::new();
    }

    let symbols = extract_symbols(language, source);
    if symbols.is_empty() {
        return chunk_by_lines(source, max_chunk_lines, file_path, language);
    }

    let lines: Vec<&str> = source.lines().collect();
    let lang = language.map(|s| s.to_string());

    symbols
        .into_iter()
        .map(|s| {
            let start = (s.start_line.saturating_sub(1)) as usize;
            let end = (s.end_line as usize).min(lines.len()).max(start + 1);
            let end = end.min(lines.len());
            let content = if start < lines.len() { lines[start..end.max(start)].join("\n") } else { String::new() };
            Chunk {
                file_path: file_path.to_string(),
                language: lang.clone(),
                kind: s.kind.clone(),
                name: Some(s.name.clone()),
                symbol: Some(s.symbol.clone()),
                start_line: s.start_line,
                end_line: s.end_line,
                content,
            }
        })
        .collect()
}

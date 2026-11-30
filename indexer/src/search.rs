//! Structural / regex / symbol search across a repository.

use std::path::Path;

use globset::{Glob, GlobSet, GlobSetBuilder};

use crate::pb::SearchMode;
use crate::scanner::{scan_repo, ScannerOptions};
use crate::symbol::{extract_symbols, match_symbols};

/// Options for [`search_code`].
#[derive(Debug, Clone)]
pub struct SearchOptions {
    /// Maximum number of matches returned (0 = a sane default).
    pub max_results: usize,
    /// Case-sensitive matching.
    pub case_sensitive: bool,
    /// Optional language filter (e.g. `"rust"`).
    pub language: Option<String>,
    /// Optional repository-relative prefix filter.
    pub path_filter: Option<String>,
    /// Optional include globs.
    pub include_globs: Vec<String>,
    /// Optional exclude globs.
    pub exclude_globs: Vec<String>,
    /// Honor `.gitignore`.
    pub respect_gitignore: bool,
    /// Max file size to scan.
    pub max_file_size_bytes: u64,
}

impl Default for SearchOptions {
    fn default() -> Self {
        Self {
            max_results: 100,
            case_sensitive: true,
            language: None,
            path_filter: None,
            include_globs: Vec::new(),
            exclude_globs: Vec::new(),
            respect_gitignore: true,
            max_file_size_bytes: 1_048_576,
        }
    }
}

/// A single match.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SearchMatch {
    /// Repository-relative file path.
    pub file_path: String,
    /// 1-based line.
    pub line: u32,
    /// 1-based column.
    pub column: u32,
    /// Full text of the matching line.
    pub line_text: String,
    /// Enclosing symbol, if known.
    pub symbol: String,
    /// Symbol kind if this match is a symbol definition.
    pub kind: String,
}

/// Search outcome.
#[derive(Debug, Clone)]
pub struct SearchOutcome {
    /// Matches (truncated to `max_results`).
    pub matches: Vec<SearchMatch>,
    /// Total matches found before truncation.
    pub total_matches: u64,
    /// Whether results were truncated.
    pub truncated: bool,
}

/// Errors from searching.
#[derive(Debug, thiserror::Error)]
pub enum SearchError {
    /// Invalid regular expression.
    #[error("invalid regex: {0}")]
    InvalidRegex(String),
    /// Invalid repository root.
    #[error("invalid repository root: {0}")]
    InvalidRoot(String),
    /// Underlying I/O error.
    #[error("io error: {0}")]
    Io(#[from] std::io::Error),
}

/// Search a repository.
///
/// `mode` selects substring / regex / symbol matching. Empty `query` returns
/// no matches.
pub fn search_code(
    root: &Path,
    query: &str,
    mode: SearchMode,
    opts: &SearchOptions,
) -> Result<SearchOutcome, SearchError> {
    if query.is_empty() {
        return Ok(SearchOutcome { matches: Vec::new(), total_matches: 0, truncated: false });
    }

    let scanner_opts = ScannerOptions {
        respect_gitignore: opts.respect_gitignore,
        max_file_size_bytes: opts.max_file_size_bytes,
        skip_binary: true,
        skip_hidden: true,
    };
    let files = scan_repo(root, &scanner_opts).map_err(|e| SearchError::InvalidRoot(e.to_string()))?;

    let mode = match mode {
        SearchMode::Unspecified | SearchMode::Substring => SearchMode::Substring,
        m => m,
    };

    // Build regex for regex mode (with optional case-insensitivity).
    let regex = if matches!(mode, SearchMode::Regex) {
        let pattern = if opts.case_sensitive { query.to_string() } else { format!("(?i){query}") };
        Some(regex::Regex::new(&pattern).map_err(|e| SearchError::InvalidRegex(e.to_string()))?)
    } else {
        None
    };

    let include = build_globset(&opts.include_globs);
    let exclude = build_globset(&opts.exclude_globs);

    let want_lang = opts.language.as_ref().map(|l| l.to_ascii_lowercase());
    let path_filter = opts.path_filter.as_ref().map(|p| p.trim_start_matches('/').to_string());

    let mut all: Vec<SearchMatch> = Vec::new();

    for file in &files {
        // language filter
        if let Some(want) = &want_lang {
            if file.language.as_deref().map(|l| l.to_ascii_lowercase()).as_deref() != Some(want.as_str()) {
                continue;
            }
        }
        // path filter (repo-relative prefix)
        if let Some(prefix) = &path_filter {
            if !file.rel_path.starts_with(prefix.as_str()) {
                continue;
            }
        }
        // globs
        if let Some(set) = &include {
            if !set.is_match(&file.rel_path) {
                continue;
            }
        }
        if let Some(set) = &exclude {
            if set.is_match(&file.rel_path) {
                continue;
            }
        }

        let content = match std::fs::read_to_string(&file.path) {
            Ok(c) => c,
            Err(_) => continue,
        };
        let lines: Vec<&str> = content.lines().collect();

        match mode {
            SearchMode::Symbol => {
                let syms = extract_symbols(file.language.as_deref(), &content);
                let mut syms_owned: Vec<crate::symbol::Symbol> = syms;
                for s in &mut syms_owned {
                    s.file_path = file.rel_path.clone();
                }
                for s in match_symbols(&syms_owned, query, opts.case_sensitive) {
                    let line_text = lines
                        .get((s.start_line.saturating_sub(1)) as usize)
                        .map(|l| l.to_string())
                        .unwrap_or_default();
                    all.push(SearchMatch {
                        file_path: s.file_path.clone(),
                        line: s.start_line,
                        column: 1,
                        line_text,
                        symbol: s.symbol.clone(),
                        kind: s.kind.clone(),
                    });
                }
            }
            SearchMode::Regex => {
                let re = regex.as_ref().expect("regex built for regex mode");
                for (li, line) in lines.iter().enumerate() {
                    for m in re.find_iter(line) {
                        all.push(SearchMatch {
                            file_path: file.rel_path.clone(),
                            line: (li + 1) as u32,
                            column: (m.start() + 1) as u32,
                            line_text: line.to_string(),
                            symbol: String::new(),
                            kind: String::new(),
                        });
                    }
                }
            }
            _ => {
                // substring
                let needle = if opts.case_sensitive { query.to_string() } else { query.to_ascii_lowercase() };
                for (li, line) in lines.iter().enumerate() {
                    let hay = if opts.case_sensitive { (*line).to_string() } else { line.to_ascii_lowercase() };
                    let mut start = 0usize;
                    while let Some(off) = hay[start..].find(&needle) {
                        let col = start + off + 1;
                        all.push(SearchMatch {
                            file_path: file.rel_path.clone(),
                            line: (li + 1) as u32,
                            column: col as u32,
                            line_text: line.to_string(),
                            symbol: String::new(),
                            kind: String::new(),
                        });
                        start += off + needle.len().max(1);
                        if start > hay.len() {
                            break;
                        }
                    }
                }
            }
        }
    }

    // deterministic ordering
    all.sort_by(|a, b| (a.file_path.clone(), a.line, a.column).cmp(&(b.file_path.clone(), b.line, b.column)));

    let total_matches = all.len() as u64;
    let max_results = if opts.max_results == 0 { 100 } else { opts.max_results };
    let truncated = total_matches > max_results as u64;
    all.truncate(max_results);

    Ok(SearchOutcome { matches: all, total_matches, truncated })
}

fn build_globset(patterns: &[String]) -> Option<GlobSet> {
    if patterns.is_empty() {
        return None;
    }
    let mut builder = GlobSetBuilder::new();
    for p in patterns {
        if let Ok(glob) = Glob::new(p) {
            builder.add(glob);
        }
    }
    builder.build().ok()
}

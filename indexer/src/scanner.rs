//! Repository scanning: walk files honoring `.gitignore`, skip binaries and
//! oversized files, detect language.

use std::path::{Path, PathBuf};

use crate::paths::repo_relative;

/// Errors returned while scanning a repository.
#[derive(Debug, thiserror::Error)]
pub enum ScanError {
    /// Repository root does not exist or is not a directory.
    #[error("invalid repository root: {0}")]
    InvalidRoot(String),
    /// Underlying I/O error.
    #[error("io error: {0}")]
    Io(#[from] std::io::Error),
}

/// Options controlling repository scanning.
#[derive(Debug, Clone)]
pub struct ScannerOptions {
    /// Honor `.gitignore`, `.ignore`, global gitignore, `.git/info/exclude`.
    pub respect_gitignore: bool,
    /// Skip files larger than this many bytes.
    pub max_file_size_bytes: u64,
    /// Skip binary files.
    pub skip_binary: bool,
    /// Skip hidden files/directories (dotfiles). `.git` is always skipped.
    pub skip_hidden: bool,
}

impl Default for ScannerOptions {
    fn default() -> Self {
        Self {
            respect_gitignore: true,
            max_file_size_bytes: 1_048_576,
            skip_binary: true,
            skip_hidden: true,
        }
    }
}

/// A file discovered by scanning.
#[derive(Debug, Clone)]
pub struct ScannedFile {
    /// Absolute path.
    pub path: PathBuf,
    /// Repository-relative, `/`-separated path.
    pub rel_path: String,
    /// Size in bytes.
    pub size_bytes: u64,
    /// Whether contents look binary.
    pub is_binary: bool,
    /// Detected language, if any.
    pub language: Option<String>,
}

/// Scan `root`, returning files (sorted by repo-relative path).
///
/// `.git` is always excluded. `.gitignore` is honored when
/// `opts.respect_gitignore` is set.
pub fn scan_repo(root: &Path, opts: &ScannerOptions) -> Result<Vec<ScannedFile>, ScanError> {
    let root_canon = root
        .canonicalize()
        .map_err(|_| ScanError::InvalidRoot(root.display().to_string()))?;
    if !root_canon.is_dir() {
        return Err(ScanError::InvalidRoot(root.display().to_string()));
    }

    let mut builder = ignore::WalkBuilder::new(&root_canon);
    builder
        .hidden(opts.skip_hidden)
        .git_ignore(opts.respect_gitignore)
        .git_global(opts.respect_gitignore)
        .git_exclude(opts.respect_gitignore)
        .ignore(opts.respect_gitignore)
        .parents(opts.respect_gitignore)
        .require_git(false)
        .filter_entry(|entry| entry.file_name() != ".git");

    let mut out: Vec<ScannedFile> = Vec::new();
    for result in builder.build() {
        let entry = match result {
            Ok(e) => e,
            Err(_) => continue,
        };
        let is_file = entry.file_type().map(|t| t.is_file()).unwrap_or(false);
        if !is_file {
            continue;
        }
        let path = entry.path();
        let meta = match std::fs::metadata(path) {
            Ok(m) => m,
            Err(_) => continue,
        };
        let size_bytes = meta.len();
        if size_bytes > opts.max_file_size_bytes {
            continue;
        }

        let bytes = std::fs::read(path).unwrap_or_default();
        let binary = is_binary(&bytes);
        if binary && opts.skip_binary {
            continue;
        }

        let rel_path = repo_relative(&root_canon, path);
        let language = detect_language(path);
        out.push(ScannedFile { path: path.to_path_buf(), rel_path, size_bytes, is_binary: binary, language });
    }

    out.sort_by(|a, b| a.rel_path.cmp(&b.rel_path));
    Ok(out)
}

/// Heuristic binary detection on a byte slice (NUL byte / invalid UTF-8).
#[must_use]
pub fn is_binary(bytes: &[u8]) -> bool {
    // Only inspect a prefix for speed; a NUL anywhere in it implies binary.
    let window = &bytes[..bytes.len().min(8192)];
    if window.contains(&0) {
        return true;
    }
    // If we have the full contents, require valid UTF-8.
    if bytes.len() <= 8192 {
        return std::str::from_utf8(bytes).is_err();
    }
    false
}

/// Detect a language name from a file path/extension.
#[must_use]
pub fn detect_language(path: &Path) -> Option<String> {
    let name = path.file_name()?.to_string_lossy().to_ascii_lowercase();

    // Special filenames without a meaningful extension.
    match name.as_str() {
        "dockerfile" | "containerfile" => return Some("dockerfile".to_string()),
        "makefile" | "gnumakefile" => return Some("make".to_string()),
        "cmakelists.txt" => return Some("cmake".to_string()),
        _ => {}
    }

    let ext = path.extension()?.to_string_lossy().to_ascii_lowercase();
    let lang = match ext.as_str() {
        "rs" => "rust",
        "py" | "pyi" | "pyw" => "python",
        "js" | "mjs" | "cjs" => "javascript",
        "jsx" => "javascript",
        "ts" | "mts" | "cts" => "typescript",
        "tsx" => "typescript",
        "go" => "go",
        "java" => "java",
        "kt" | "kts" => "kotlin",
        "scala" | "sc" => "scala",
        "c" | "h" => "c",
        "cc" | "cpp" | "cxx" | "c++" | "hpp" | "hh" | "hxx" => "cpp",
        "cs" => "csharp",
        "rb" => "ruby",
        "php" => "php",
        "swift" => "swift",
        "m" | "mm" => "objective-c",
        "sh" | "bash" | "zsh" | "fish" => "shell",
        "ps1" => "powershell",
        "lua" => "lua",
        "pl" | "pm" => "perl",
        "r" => "r",
        "sql" => "sql",
        "html" | "htm" => "html",
        "css" => "css",
        "scss" => "scss",
        "sass" => "sass",
        "json" => "json",
        "jsonc" => "json",
        "toml" => "toml",
        "yaml" | "yml" => "yaml",
        "xml" => "xml",
        "md" | "markdown" => "markdown",
        "txt" | "text" => "text",
        "proto" => "protobuf",
        _ => return None,
    };
    Some(lang.to_string())
}

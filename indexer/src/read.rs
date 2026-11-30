//! Safe file reading with optional line ranges and byte caps.

use std::path::Path;

use crate::paths::{safe_resolve, PathError};
use crate::scanner::detect_language;

/// Result of reading a file.
#[derive(Debug, Clone)]
pub struct ReadResult {
    /// Repository-relative path.
    pub file_path: String,
    /// Raw content of the returned range.
    pub content: String,
    /// Total number of lines in the file.
    pub total_lines: u32,
    /// Actual first line returned (1-based).
    pub start_line: u32,
    /// Actual last line returned (1-based inclusive).
    pub end_line: u32,
    /// Whether content was cut by the byte cap.
    pub truncated: bool,
    /// Detected language, if any.
    pub language: Option<String>,
}

/// Default maximum bytes returned.
pub const DEFAULT_MAX_BYTES: u64 = 1_048_576;

/// Read `file` (repository-relative) under `root`.
///
/// `start_line`/`end_line` are 1-based; 0 means "from beginning"/"to end".
/// `max_bytes` of 0 uses [`DEFAULT_MAX_BYTES`]. Path is safely resolved; see
/// [`crate::paths::safe_resolve`].
pub fn read_file(
    root: &Path,
    file: &str,
    start_line: u32,
    end_line: u32,
    max_bytes: u64,
) -> Result<ReadResult, PathError> {
    let resolved = safe_resolve(root, file)?;

    if !resolved.exists() {
        return Err(PathError::NotFound(file.to_string()));
    }
    if !resolved.is_file() {
        return Err(PathError::NotFound(format!("not a file: {file}")));
    }

    let bytes = std::fs::read(&resolved)?;
    let text = String::from_utf8_lossy(&bytes);
    let all_lines: Vec<&str> = text.lines().collect();
    let total_lines = all_lines.len() as u32;

    // 1-based inclusive range; 0 = unbounded.
    let start = if start_line == 0 { 1 } else { start_line.max(1) };
    let end = if end_line == 0 { total_lines } else { end_line.min(total_lines) };
    let (start, end) = if total_lines == 0 { (1, 0) } else { (start.min(total_lines), end.max(start.min(total_lines)).min(total_lines)) };

    let slice: &[&str] = if total_lines == 0 || start > end {
        &[]
    } else {
        &all_lines[(start - 1) as usize..end as usize]
    };
    let mut content = slice.join("\n");

    // Byte cap (on a UTF-8 char boundary).
    let cap = if max_bytes == 0 { DEFAULT_MAX_BYTES } else { max_bytes } as usize;
    let mut truncated = false;
    if content.len() > cap {
        let mut cut = cap;
        while cut > 0 && !content.is_char_boundary(cut) {
            cut -= 1;
        }
        content.truncate(cut);
        truncated = true;
    }

    // repo-relative rendering
    let file_path = {
        let root_canon = root.canonicalize().unwrap_or_else(|_| root.to_path_buf());
        resolved
            .strip_prefix(&root_canon)
            .map(|p| p.to_string_lossy().replace('\\', "/"))
            .unwrap_or_else(|_| file.to_string())
    };

    Ok(ReadResult {
        file_path,
        content,
        total_lines,
        start_line: if total_lines == 0 { 0 } else { start },
        end_line: if total_lines == 0 { 0 } else { end },
        truncated,
        language: detect_language(&resolved),
    })
}

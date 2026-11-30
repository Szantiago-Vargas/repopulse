//! Safe repository-relative path resolution.
//!
//! Guarantees that resolved paths stay inside the repository root: rejects
//! absolute paths, `..` escapes, and symlink escapes.

use std::ffi::OsString;
use std::path::{Component, Path, PathBuf};

/// Errors returned when resolving a repository-relative path.
#[derive(Debug, thiserror::Error)]
pub enum PathError {
    /// The supplied path was absolute.
    #[error("path must be repository-relative, got absolute path: {0}")]
    Absolute(String),
    /// The supplied path attempted to escape the repository root.
    #[error("path escapes repository root: {0}")]
    Escape(String),
    /// The repository root does not exist.
    #[error("repository root does not exist: {0}")]
    MissingRoot(String),
    /// The target path does not exist.
    #[error("path does not exist: {0}")]
    NotFound(String),
    /// Underlying I/O error.
    #[error("io error: {0}")]
    Io(#[from] std::io::Error),
}

/// Resolve `rel` against `root`, ensuring the result stays inside `root`.
///
/// Returns the canonicalized absolute path. Rejects absolute `rel`, `..`
/// escapes, and symlinks that point outside `root`.
pub fn safe_resolve(root: &Path, rel: &str) -> Result<PathBuf, PathError> {
    // Canonicalize the root (must exist).
    let root_canon = root
        .canonicalize()
        .map_err(|_| PathError::MissingRoot(root.display().to_string()))?;

    let rel_path = Path::new(rel);
    if rel_path.is_absolute() {
        return Err(PathError::Absolute(rel.to_string()));
    }

    // Normalize components lexically, tracking depth so `..` can never escape.
    let mut stack: Vec<OsString> = Vec::new();
    for comp in rel_path.components() {
        match comp {
            Component::Normal(c) => stack.push(c.to_os_string()),
            Component::CurDir => {}
            Component::ParentDir => {
                if stack.pop().is_none() {
                    return Err(PathError::Escape(rel.to_string()));
                }
            }
            Component::RootDir | Component::Prefix(_) => {
                return Err(PathError::Absolute(rel.to_string()));
            }
        }
    }

    let mut out = root_canon.clone();
    for part in &stack {
        out.push(part);
    }

    // Canonicalize to resolve symlinks; if it cannot be resolved (e.g. it does
    // not exist yet), fall back to the lexical path for the prefix check.
    let canon = out.canonicalize().unwrap_or_else(|_| out.clone());
    if !canon.starts_with(&root_canon) {
        return Err(PathError::Escape(rel.to_string()));
    }

    Ok(canon)
}

/// Render `path` as a repository-relative, `/`-separated string under `root`.
///
/// Falls back to a lossy string if `path` is not under `root`.
#[must_use]
pub fn repo_relative(root: &Path, path: &Path) -> String {
    // Try both raw and canonicalized roots/paths.
    let rel = path
        .strip_prefix(root)
        .ok()
        .map(|p| p.to_path_buf())
        .or_else(|| {
            let r = root.canonicalize().ok()?;
            let p = path.canonicalize().ok()?;
            p.strip_prefix(&r).ok().map(|x| x.to_path_buf())
        });

    match rel {
        Some(p) => p.to_string_lossy().replace('\\', "/"),
        None => path.to_string_lossy().replace('\\', "/"),
    }
}

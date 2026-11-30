//! gRPC adapter: maps `indexer.v1.Indexer` RPCs to library logic.
//!
//! Kept thin; all logic lives in framework-agnostic modules.

use std::path::PathBuf;

use tonic::{Request, Response, Status};

use crate::chunker::{chunk_source, Chunk};
use crate::pb::indexer_server::Indexer;
use crate::pb::{
    CodeChunk, FileEntry, IndexRepoRequest, IndexRepoResponse, ListFilesRequest, ListFilesResponse,
    ReadFileRequest, ReadFileResponse, SearchCodeRequest, SearchCodeResponse, SearchMatch,
    SearchMode,
};
use crate::read::read_file;
use crate::scanner::{scan_repo, ScannerOptions};
use crate::search::{search_code, SearchOptions};

/// gRPC service implementing `indexer.v1.Indexer`.
#[derive(Debug, Default, Clone)]
pub struct IndexerService;

impl IndexerService {
    /// Create a new service.
    #[must_use]
    pub fn new() -> Self {
        Self
    }
}

fn chunk_to_pb(c: Chunk) -> CodeChunk {
    CodeChunk {
        file_path: c.file_path,
        language: c.language.unwrap_or_default(),
        kind: c.kind,
        name: c.name.unwrap_or_default(),
        symbol: c.symbol.unwrap_or_default(),
        start_line: c.start_line,
        end_line: c.end_line,
        content: c.content,
    }
}

fn resolve_root(repo_path: &str) -> Result<PathBuf, Status> {
    if repo_path.is_empty() {
        return Err(Status::invalid_argument("repo_path is required"));
    }
    let p = PathBuf::from(repo_path);
    let canon = p.canonicalize().map_err(|_| Status::not_found(format!("repo_path not found: {repo_path}")))?;
    if !canon.is_dir() {
        return Err(Status::invalid_argument(format!("repo_path is not a directory: {repo_path}")));
    }
    Ok(canon)
}

#[tonic::async_trait]
impl Indexer for IndexerService {
    async fn index_repo(&self, request: Request<IndexRepoRequest>) -> Result<Response<IndexRepoResponse>, Status> {
        let req = request.into_inner();

        if req.repo_path.is_empty() && !req.repo_url.is_empty() {
            return Err(Status::unimplemented(
                "cloning repo_url is not implemented; provide repo_path to a local checkout",
            ));
        }
        let root = resolve_root(&req.repo_path)?;

        let scanner_opts = ScannerOptions {
            respect_gitignore: req.respect_gitignore.unwrap_or(true),
            ..ScannerOptions::default()
        };
        let scanned = scan_repo(&root, &scanner_opts).map_err(|e| Status::internal(e.to_string()))?;
        let files_scanned = scanned.len() as u64;

        let max_chunks = req.max_chunks as usize;
        let max_chunk_lines = req.max_chunk_lines as usize;

        let mut chunks: Vec<CodeChunk> = Vec::new();
        let mut files_indexed: u64 = 0;
        let mut truncated = false;

        for file in &scanned {
            if file.is_binary {
                continue;
            }
            let src = match std::fs::read_to_string(&file.path) {
                Ok(s) => s,
                Err(_) => continue,
            };
            let file_chunks = chunk_source(&file.rel_path, file.language.as_deref(), &src, max_chunk_lines);
            if !file_chunks.is_empty() {
                files_indexed += 1;
            }
            for c in file_chunks {
                chunks.push(chunk_to_pb(c));
                if max_chunks != 0 && chunks.len() >= max_chunks {
                    truncated = true;
                    break;
                }
            }
            if truncated {
                break;
            }
        }

        let chunks_extracted = chunks.len() as u64;

        Ok(Response::new(IndexRepoResponse {
            repo_id: req.repo_id,
            root_path: root.to_string_lossy().to_string(),
            files_scanned,
            files_indexed,
            chunks_extracted,
            chunks,
            truncated,
        }))
    }

    async fn search_code(&self, request: Request<SearchCodeRequest>) -> Result<Response<SearchCodeResponse>, Status> {
        let req = request.into_inner();
        let root = resolve_root(&req.repo_path)?;

        let mode = SearchMode::try_from(req.mode).unwrap_or(SearchMode::Substring);
        let opts = SearchOptions {
            max_results: req.max_results as usize,
            case_sensitive: req.case_sensitive,
            language: if req.language.is_empty() { None } else { Some(req.language.clone()) },
            path_filter: if req.path_filter.is_empty() { None } else { Some(req.path_filter.clone()) },
            include_globs: req.include_globs.clone(),
            exclude_globs: req.exclude_globs.clone(),
            ..SearchOptions::default()
        };

        let outcome = search_code(&root, &req.query, mode, &opts).map_err(|e| match e {
            crate::search::SearchError::InvalidRegex(m) => Status::invalid_argument(m),
            other => Status::internal(other.to_string()),
        })?;

        let matches = outcome
            .matches
            .into_iter()
            .map(|m| SearchMatch {
                file_path: m.file_path,
                line: m.line,
                column: m.column,
                line_text: m.line_text,
                symbol: m.symbol,
                kind: m.kind,
            })
            .collect();

        Ok(Response::new(SearchCodeResponse { matches, total_matches: outcome.total_matches, truncated: outcome.truncated }))
    }

    async fn read_file(&self, request: Request<ReadFileRequest>) -> Result<Response<ReadFileResponse>, Status> {
        let req = request.into_inner();
        let root = resolve_root(&req.repo_path)?;

        let result = read_file(&root, &req.file_path, req.start_line, req.end_line, req.max_bytes).map_err(|e| match e {
            crate::paths::PathError::Escape(_) | crate::paths::PathError::Absolute(_) => Status::permission_denied(e.to_string()),
            crate::paths::PathError::NotFound(_) => Status::not_found(e.to_string()),
            other => Status::internal(other.to_string()),
        })?;

        Ok(Response::new(ReadFileResponse {
            file_path: result.file_path,
            content: result.content,
            total_lines: result.total_lines,
            start_line: result.start_line,
            end_line: result.end_line,
            truncated: result.truncated,
            language: result.language.unwrap_or_default(),
        }))
    }

    async fn list_files(&self, request: Request<ListFilesRequest>) -> Result<Response<ListFilesResponse>, Status> {
        let req = request.into_inner();
        let root = resolve_root(&req.repo_path)?;

        let scanner_opts = ScannerOptions {
            respect_gitignore: req.respect_gitignore.unwrap_or(true),
            ..ScannerOptions::default()
        };
        let scanned = scan_repo(&root, &scanner_opts).map_err(|e| Status::internal(e.to_string()))?;

        let prefix = req.path_filter.trim_start_matches('/').to_string();
        let include = req.include_globs.clone();
        let exclude = req.exclude_globs.clone();

        let include_set = build_globset(&include);
        let exclude_set = build_globset(&exclude);

        let max_results = req.max_results as usize;

        let mut files: Vec<FileEntry> = Vec::new();
        let mut truncated = false;
        for f in scanned {
            if !prefix.is_empty() && !f.rel_path.starts_with(prefix.as_str()) {
                continue;
            }
            if let Some(set) = &include_set {
                if !set.is_match(&f.rel_path) {
                    continue;
                }
            }
            if let Some(set) = &exclude_set {
                if set.is_match(&f.rel_path) {
                    continue;
                }
            }
            files.push(FileEntry {
                path: f.rel_path,
                size_bytes: f.size_bytes,
                is_binary: f.is_binary,
                language: f.language.unwrap_or_default(),
            });
            if max_results != 0 && files.len() >= max_results {
                truncated = true;
                break;
            }
        }

        Ok(Response::new(ListFilesResponse { files, truncated }))
    }
}

fn build_globset(patterns: &[String]) -> Option<globset::GlobSet> {
    if patterns.is_empty() {
        return None;
    }
    let mut builder = globset::GlobSetBuilder::new();
    for p in patterns {
        if let Ok(glob) = globset::Glob::new(p) {
            builder.add(glob);
        }
    }
    builder.build().ok()
}

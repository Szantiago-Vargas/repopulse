//! TDD smoke test for the gRPC `Indexer` service over a real transport.

use std::fs;

use repopulse_indexer::pb::indexer_client::IndexerClient;
use repopulse_indexer::pb::indexer_server::IndexerServer;
use repopulse_indexer::pb::{
    IndexRepoRequest, ListFilesRequest, ReadFileRequest, SearchCodeRequest, SearchMode,
};
use repopulse_indexer::IndexerService;

#[tokio::test]
async fn grpc_server_end_to_end() {
    // Build a tiny repo fixture.
    let tmp = tempfile::tempdir().unwrap();
    let root = tmp.path();
    fs::create_dir_all(root.join("src")).unwrap();
    fs::write(root.join("src/lib.rs"), "pub fn needle() {}\n").unwrap();
    fs::write(root.join("README.md"), "# demo\n").unwrap();
    let repo_path = root.to_string_lossy().to_string();

    // Start the server on an ephemeral port.
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let incoming = tokio_stream::wrappers::TcpListenerStream::new(listener);

    let server = tokio::spawn(async move {
        tonic::transport::Server::builder()
            .add_service(IndexerServer::new(IndexerService::new()))
            .serve_with_incoming(incoming)
            .await
            .unwrap();
    });

    // Connect a generated client.
    let mut client = IndexerClient::connect(format!("http://{addr}")).await.unwrap();

    // ListFiles
    let list = client
        .list_files(ListFilesRequest { repo_path: repo_path.clone(), ..Default::default() })
        .await
        .unwrap()
        .into_inner();
    assert!(list.files.iter().any(|f| f.path == "src/lib.rs"));

    // SearchCode (symbol)
    let search = client
        .search_code(SearchCodeRequest {
            repo_path: repo_path.clone(),
            query: "needle".to_string(),
            mode: SearchMode::Symbol as i32,
            ..Default::default()
        })
        .await
        .unwrap()
        .into_inner();
    assert!(search.matches.iter().any(|m| m.file_path == "src/lib.rs"));

    // ReadFile
    let read = client
        .read_file(ReadFileRequest { repo_path: repo_path.clone(), file_path: "src/lib.rs".to_string(), ..Default::default() })
        .await
        .unwrap()
        .into_inner();
    assert!(read.content.contains("needle"));

    // IndexRepo
    let idx = client
        .index_repo(IndexRepoRequest { repo_path: repo_path.clone(), ..Default::default() })
        .await
        .unwrap()
        .into_inner();
    assert!(idx.files_indexed >= 1);
    assert!(idx.chunks_extracted >= 1);
    assert!(idx.chunks.iter().any(|c| c.name == "needle"));

    server.abort();
}

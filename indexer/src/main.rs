//! RepoPulse code indexer gRPC server.
#![allow(clippy::result_large_err)]
//!
//! Binds `INDEXER_BIND_ADDR` (default `0.0.0.0:50051`).

use tonic::transport::Server;

use repopulse_indexer::pb::indexer_server::IndexerServer;
use repopulse_indexer::IndexerService;

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| tracing_subscriber::EnvFilter::new("info")),
        )
        .init();

    let addr_str =
        std::env::var("INDEXER_BIND_ADDR").unwrap_or_else(|_| "0.0.0.0:50051".to_string());
    let addr: std::net::SocketAddr = addr_str.parse()?;

    let service = IndexerService::new();

    tracing::info!("repopulse-indexer listening on {addr}");

    Server::builder()
        .add_service(IndexerServer::new(service))
        .serve(addr)
        .await?;

    Ok(())
}

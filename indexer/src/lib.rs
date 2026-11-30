//! RepoPulse — Code Indexer & Search microservice.
//!
//! Library core (framework-agnostic, unit-tested) plus a thin gRPC adapter
//! ([`service`]). The Protobuf contract is generated from
//! `/proto/indexer.proto` into [`pb`].
//!
//! Clean architecture: pure logic in [`scanner`], [`chunker`], [`symbol`],
//! [`search`], [`read`], [`paths`]; I/O and transport isolated in [`service`].

/// Generated Protobuf + gRPC types (`indexer.v1`).
pub mod pb {
    #![allow(clippy::all)]
    #![allow(missing_docs)]
    tonic::include_proto!("indexer.v1");
}

pub mod chunker;
pub mod paths;
pub mod read;
pub mod scanner;
pub mod search;
pub mod service;
pub mod symbol;

pub use service::IndexerService;

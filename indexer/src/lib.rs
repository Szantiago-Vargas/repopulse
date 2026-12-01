//! RepoPulse — Code Indexer & Search microservice.
//!
//! Library core (framework-agnostic, unit-tested) plus a thin gRPC adapter
//! ([`service`]). The Protobuf contract is generated from
//! `/proto/indexer.proto` into [`pb`].
//!
//! Clean architecture: pure logic in [`scanner`], [`chunker`], [`symbol`],
//! [`search`], [`read`], [`paths`]; I/O and transport isolated in [`service`].

// gRPC handlers must return `Result<_, tonic::Status>` per the `tonic`-generated
// `indexer.v1.Indexer` trait; `tonic::Status` is a large error type and cannot
// be boxed without breaking the trait. Allow `clippy::result_large_err`.
#![allow(clippy::result_large_err)]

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

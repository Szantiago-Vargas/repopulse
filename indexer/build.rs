//! Build script: generate Rust protobuf + gRPC code from `/proto/indexer.proto`.
//!
//! `protoc` is provided by `protoc-bin-vendored`, so no system `protoc` is
//! required. The contract lives at the repository root in `/proto`.

use std::path::PathBuf;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Repository root is one level up from this crate.
    let proto_root: PathBuf = PathBuf::from("../proto");
    let proto_file = proto_root.join("indexer.proto");

    println!("cargo:rerun-if-changed={}", proto_file.display());
    println!("cargo:rerun-if-changed={}", proto_root.display());
    println!("cargo:rerun-if-changed=build.rs");

    // Use a vendored `protoc` binary; fall back to PATH if resolution fails.
    if let Ok(protoc) = protoc_bin_vendored::protoc_bin_path() {
        std::env::set_var("PROTOC", protoc);
    }

    tonic_build::configure()
        .build_server(true)
        .build_client(true)
        .compile_protos(&[proto_file], &[proto_root])?;

    Ok(())
}

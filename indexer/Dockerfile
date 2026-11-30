# syntax=docker/dockerfile:1
# RepoPulse code indexer (Rust + tonic gRPC).
# Build context = repository root (the Protobuf contract lives in /proto).
#
#   docker build -f indexer/Dockerfile -t repopulse-indexer .

# ----------------------------- builder -----------------------------
FROM rust:1.93-bookworm AS builder

# protoc for protobuf codegen (protoc-bin-vendored is also bundled as fallback).
RUN apt-get update \
    && apt-get install -y --no-install-recommends protobuf-compiler ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Protobuf contract + crate source.
COPY proto/ ./proto/
COPY indexer/ ./indexer/

WORKDIR /app/indexer
RUN cargo build --release

# ----------------------------- runtime -----------------------------
FROM debian:bookworm-slim AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --shell /bin/false app

COPY --from=builder /app/indexer/target/release/repopulse-indexer /usr/local/bin/repopulse-indexer

USER app
ENV INDEXER_BIND_ADDR=0.0.0.0:50051
EXPOSE 50051

ENTRYPOINT ["repopulse-indexer"]

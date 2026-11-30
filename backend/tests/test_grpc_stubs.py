"""Python gRPC stubs generated from indexer.proto."""

from __future__ import annotations

from app.indexer.pb import indexer_pb2, indexer_pb2_grpc


def test_stubs_generated_and_importable() -> None:
    assert hasattr(indexer_pb2_grpc, "IndexerStub")
    assert hasattr(indexer_pb2_grpc, "IndexerServicer")
    assert hasattr(indexer_pb2_grpc, "add_IndexerServicer_to_server")


def test_service_rpcs_present() -> None:
    for rpc in ("IndexRepo", "SearchCode", "ReadFile", "ListFiles"):
        assert hasattr(indexer_pb2_grpc.IndexerServicer, rpc)


def test_message_types() -> None:
    assert hasattr(indexer_pb2, "IndexRepoRequest")
    assert hasattr(indexer_pb2, "IndexRepoResponse")
    assert hasattr(indexer_pb2, "SearchCodeRequest")
    assert hasattr(indexer_pb2, "ReadFileRequest")
    assert hasattr(indexer_pb2, "ListFilesRequest")
    assert hasattr(indexer_pb2, "CodeChunk")
    assert hasattr(indexer_pb2, "SearchMatch")
    assert hasattr(indexer_pb2, "FileEntry")


def test_search_mode_enum_values() -> None:
    assert indexer_pb2.SEARCH_MODE_SUBSTRING == 1
    assert indexer_pb2.SEARCH_MODE_REGEX == 2
    assert indexer_pb2.SEARCH_MODE_SYMBOL == 3


def test_construct_request() -> None:
    req = indexer_pb2.IndexRepoRequest(repo_path="/tmp/x", repo_id="r", respect_gitignore=True, max_chunks=10)
    assert req.repo_path == "/tmp/x"
    assert req.respect_gitignore is True
    assert req.max_chunks == 10

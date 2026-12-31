import pytest
from unittest.mock import patch

from langchain_core.documents import Document

from app.services.rag.chunker import (
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    create_text_splitter,
    create_document_chunks,
)


def test_splitter_configuration():
    splitter = create_text_splitter()

    assert splitter._chunk_size == CHUNK_SIZE == 700
    assert splitter._chunk_overlap == CHUNK_OVERLAP == 100


def test_empty_document_list_returns_empty_chunks():
    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=[],
    ):
        chunks = create_document_chunks()

    assert chunks == []


def test_empty_page_content_returns_no_chunks():
    documents = [
        Document(
            page_content="",
            metadata={"document_id": "DOC-01", "page_number": 1},
        )
    ]

    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=documents,
    ):
        chunks = create_document_chunks()

    assert chunks == []


def test_short_document_produces_one_chunk():
    content = "SmileCare clinic operates Monday to Friday."

    documents = [
        Document(
            page_content=content,
            metadata={"document_id": "DOC-01", "page_number": 1},
        )
    ]

    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=documents,
    ):
        chunks = create_document_chunks()

    assert len(chunks) == 1
    assert chunks[0].page_content == content


def test_long_document_produces_multiple_chunks():
    documents = [
        Document(
            page_content=" ".join(["clinic policy"] * 200),
            metadata={"document_id": "DOC-01", "page_number": 1},
        )
    ]

    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=documents,
    ):
        chunks = create_document_chunks()

    assert len(chunks) > 1


def test_no_chunk_exceeds_configured_size():
    documents = [
        Document(
            page_content=" ".join(["policy information"] * 200),
            metadata={"document_id": "DOC-01", "page_number": 1},
        )
    ]

    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=documents,
    ):
        chunks = create_document_chunks()

    assert chunks
    assert all(len(chunk.page_content) <= CHUNK_SIZE for chunk in chunks)


def test_adjacent_chunks_preserve_overlap():
    documents = [
        Document(
            page_content="x" * 1600,
            metadata={"document_id": "DOC-01", "page_number": 1},
        )
    ]

    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=documents,
    ):
        chunks = create_document_chunks()

    assert len(chunks) > 1

    assert (
        chunks[1].metadata["start_index"]
        < chunks[0].metadata["start_index"] + len(chunks[0].page_content)
    )

    assert (
        chunks[1].page_content.startswith(
            chunks[0].page_content[-CHUNK_OVERLAP:]
        )
    )


def test_original_metadata_is_preserved():
    metadata = {
        "document_id": "DOC-03",
        "page_number": 4,
        "title": "Cancellation Policy",
        "category": "appointments",
    }

    documents = [
        Document(
            page_content="Cancellation policy information.",
            metadata=metadata.copy(),
        )
    ]

    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=documents,
    ):
        chunks = create_document_chunks()

    assert len(chunks) == 1

    for key, value in metadata.items():
        assert chunks[0].metadata[key] == value


def test_chunk_ids_are_unique_and_sequential():
    documents = [
        Document(
            page_content="First document content.",
            metadata={"document_id": "DOC-01", "page_number": 1},
        ),
        Document(
            page_content="Second document content.",
            metadata={"document_id": "DOC-02", "page_number": 1},
        ),
    ]

    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=documents,
    ):
        chunks = create_document_chunks()

    chunk_ids = [chunk.metadata["chunk_id"] for chunk in chunks]

    assert len(chunk_ids) == len(set(chunk_ids))
    assert chunk_ids == [
        f"CHUNK-{index:05d}"
        for index in range(1, len(chunks) + 1)
    ]


def test_multiple_documents_are_processed():
    documents = [
        Document(
            page_content="First policy document.",
            metadata={"document_id": "DOC-01", "page_number": 1},
        ),
        Document(
            page_content="Second policy document.",
            metadata={"document_id": "DOC-02", "page_number": 2},
        ),
    ]

    with patch(
        "app.services.rag.chunker.extract_pdf_documents",
        return_value=documents,
    ):
        chunks = create_document_chunks()

    document_ids = {
        chunk.metadata["document_id"]
        for chunk in chunks
    }

    assert document_ids == {"DOC-01", "DOC-02"}
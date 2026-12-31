from unittest.mock import MagicMock, patch

import pytest
from langchain_core.documents import Document

from app.services.rag import vector_store


def create_documents():
    return [
        Document(
            page_content="Clinic operating hours are Monday to Friday.",
            metadata={
                "document_id": "DOC-01",
                "chunk_id": "CHUNK-00001",
            },
        ),
        Document(
            page_content="Refunds take 5 to 7 business days.",
            metadata={
                "document_id": "DOC-04",
                "chunk_id": "CHUNK-00002",
            },
        ),
    ]


def test_create_embedding_model_uses_configured_settings():
    with patch(
        "app.services.rag.vector_store.OllamaEmbeddings"
    ) as embeddings_mock:
        result = vector_store.create_embedding_model()

    embeddings_mock.assert_called_once_with(
        model=vector_store.settings.OLLAMA_EMBEDDING_MODEL,
        base_url=vector_store.settings.OLLAMA_BASE_URL,
    )
    assert result == embeddings_mock.return_value


def test_get_vector_store_uses_configured_chroma_settings():
    with (
        patch(
            "app.services.rag.vector_store.create_embedding_model"
        ) as embedding_mock,
        patch(
            "app.services.rag.vector_store.Chroma"
        ) as chroma_mock,
    ):
        result = vector_store.get_vector_store()

    chroma_mock.assert_called_once_with(
        collection_name=vector_store.COLLECTION_NAME,
        embedding_function=embedding_mock.return_value,
        persist_directory=vector_store.settings.CHROMA_PERSIST_DIRECTORY,
        collection_metadata={"hnsw:space": "cosine"},
    )
    assert result == chroma_mock.return_value


def test_index_policy_chunks_rejects_empty_chunks():
    with (
        patch(
            "app.services.rag.vector_store.create_document_chunks",
            return_value=[],
        ),
        patch(
            "app.services.rag.vector_store.get_vector_store"
        ) as store_mock,
    ):
        with pytest.raises(
            ValueError,
            match="No policy chunks available for indexing",
        ):
            vector_store.index_policy_chunks()

    store_mock.assert_not_called()


def test_index_policy_chunks_deletes_existing_document_entries():
    documents = create_documents()
    mock_store = MagicMock()

    with (
        patch(
            "app.services.rag.vector_store.create_document_chunks",
            return_value=documents,
        ),
        patch(
            "app.services.rag.vector_store.get_vector_store",
            return_value=mock_store,
        ),
    ):
        vector_store.index_policy_chunks()

    assert mock_store.delete.call_count == 2
    mock_store.delete.assert_any_call(
        where={"document_id": "DOC-01"}
    )
    mock_store.delete.assert_any_call(
        where={"document_id": "DOC-04"}
    )


def test_index_policy_chunks_adds_documents_with_chunk_ids():
    documents = create_documents()
    mock_store = MagicMock()

    with (
        patch(
            "app.services.rag.vector_store.create_document_chunks",
            return_value=documents,
        ),
        patch(
            "app.services.rag.vector_store.get_vector_store",
            return_value=mock_store,
        ),
    ):
        vector_store.index_policy_chunks()

    mock_store.add_documents.assert_called_once_with(
        documents=documents,
        ids=["CHUNK-00001", "CHUNK-00002"],
    )


def test_index_policy_chunks_returns_vector_store():
    documents = create_documents()
    mock_store = MagicMock()

    with (
        patch(
            "app.services.rag.vector_store.create_document_chunks",
            return_value=documents,
        ),
        patch(
            "app.services.rag.vector_store.get_vector_store",
            return_value=mock_store,
        ),
    ):
        result = vector_store.index_policy_chunks()

    assert result is mock_store


def test_index_policy_chunks_propagates_delete_error():
    documents = create_documents()
    mock_store = MagicMock()
    mock_store.delete.side_effect = RuntimeError("Chroma delete failed")

    with (
        patch(
            "app.services.rag.vector_store.create_document_chunks",
            return_value=documents,
        ),
        patch(
            "app.services.rag.vector_store.get_vector_store",
            return_value=mock_store,
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Chroma delete failed",
        ):
            vector_store.index_policy_chunks()


def test_index_policy_chunks_propagates_add_documents_error():
    documents = create_documents()
    mock_store = MagicMock()
    mock_store.add_documents.side_effect = RuntimeError(
        "Chroma insertion failed"
    )

    with (
        patch(
            "app.services.rag.vector_store.create_document_chunks",
            return_value=documents,
        ),
        patch(
            "app.services.rag.vector_store.get_vector_store",
            return_value=mock_store,
        ),
    ):
        with pytest.raises(
            RuntimeError,
            match="Chroma insertion failed",
        ):
            vector_store.index_policy_chunks()

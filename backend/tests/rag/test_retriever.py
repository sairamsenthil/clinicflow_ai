from unittest.mock import MagicMock, patch

import pytest
from langchain_core.documents import Document

from app.services.rag.retriever import (
    DEFAULT_TOP_K,
    MIN_RELEVANCE_SCORE,
    retrieve_policy_chunks,
    retrieve_policy_chunks_with_scores,
    is_retrieval_relevant,
)


def create_document():
    return Document(
        page_content="SmileCare clinic policy information.",
        metadata={
            "document_id": "DOC-01",
            "category": "Clinic Information",
            "page_number": 1,
        },
    )


def test_empty_query_raises_value_error():
    with pytest.raises(ValueError, match="Search query cannot be empty"):
        retrieve_policy_chunks_with_scores("")


def test_whitespace_query_raises_value_error():
    with pytest.raises(ValueError, match="Search query cannot be empty"):
        retrieve_policy_chunks_with_scores("   ")


@pytest.mark.parametrize("k", [0, -1, -5])
def test_invalid_k_raises_value_error(k):
    with pytest.raises(ValueError, match="k must be greater than zero"):
        retrieve_policy_chunks_with_scores("clinic hours", k=k)


def test_default_top_k_is_three():
    assert DEFAULT_TOP_K == 3


def test_query_is_stripped_before_vector_search():
    mock_store = MagicMock()
    mock_store.similarity_search_with_relevance_scores.return_value = []

    with patch(
        "app.services.rag.retriever.get_vector_store",
        return_value=mock_store,
    ):
        results = retrieve_policy_chunks_with_scores("  clinic hours  ")

    assert results == []

    mock_store.similarity_search_with_relevance_scores.assert_called_once_with(
        query="clinic hours",
        k=DEFAULT_TOP_K,
        filter=None,
    )


def test_category_filter_is_applied():
    mock_store = MagicMock()
    mock_store.similarity_search_with_relevance_scores.return_value = []

    with patch(
        "app.services.rag.retriever.get_vector_store",
        return_value=mock_store,
    ):
        retrieve_policy_chunks_with_scores(
            "clinic hours",
            category="Clinic Information",
        )

    mock_store.similarity_search_with_relevance_scores.assert_called_once_with(
        query="clinic hours",
        k=DEFAULT_TOP_K,
        filter={"category": "Clinic Information"},
    )


def test_document_id_filter_is_applied():
    mock_store = MagicMock()
    mock_store.similarity_search_with_relevance_scores.return_value = []

    with patch(
        "app.services.rag.retriever.get_vector_store",
        return_value=mock_store,
    ):
        retrieve_policy_chunks_with_scores(
            "refund policy",
            document_id="DOC-04",
        )

    mock_store.similarity_search_with_relevance_scores.assert_called_once_with(
        query="refund policy",
        k=DEFAULT_TOP_K,
        filter={"document_id": "DOC-04"},
    )


def test_combined_metadata_filters_are_applied():
    mock_store = MagicMock()
    mock_store.similarity_search_with_relevance_scores.return_value = []

    with patch(
        "app.services.rag.retriever.get_vector_store",
        return_value=mock_store,
    ):
        retrieve_policy_chunks_with_scores(
            "clinic information",
            category="Clinic Information",
            document_id="DOC-01",
            k=5,
        )

    mock_store.similarity_search_with_relevance_scores.assert_called_once_with(
        query="clinic information",
        k=5,
        filter={
            "category": "Clinic Information",
            "document_id": "DOC-01",
        },
    )


def test_retrieve_policy_chunks_returns_documents_only():
    document = create_document()

    mock_store = MagicMock()
    mock_store.similarity_search_with_relevance_scores.return_value = [
        (document, 0.85),
    ]

    with patch(
        "app.services.rag.retriever.get_vector_store",
        return_value=mock_store,
    ):
        results = retrieve_policy_chunks("clinic hours")

    assert results == [document]
    assert all(isinstance(item, Document) for item in results)


def test_retriever_returns_document_score_pairs():
    document = create_document()

    mock_store = MagicMock()
    mock_store.similarity_search_with_relevance_scores.return_value = [
        (document, 0.85),
    ]

    with patch(
        "app.services.rag.retriever.get_vector_store",
        return_value=mock_store,
    ):
        results = retrieve_policy_chunks_with_scores("clinic hours")

    assert results == [(document, 0.85)]


def test_retrieval_is_relevant_at_threshold():
    results = [(create_document(), MIN_RELEVANCE_SCORE)]

    assert is_retrieval_relevant(results) is True


def test_retrieval_is_relevant_above_threshold():
    results = [(create_document(), 0.85)]

    assert is_retrieval_relevant(results) is True


def test_retrieval_is_irrelevant_below_threshold():
    results = [(create_document(), 0.30)]

    assert is_retrieval_relevant(results) is False


def test_retrieval_uses_highest_score():
    results = [
        (create_document(), 0.20),
        (create_document(), 0.75),
        (create_document(), 0.35),
    ]

    assert is_retrieval_relevant(results) is True


def test_empty_results_are_irrelevant():
    assert is_retrieval_relevant([]) is False

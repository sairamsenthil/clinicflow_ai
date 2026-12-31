from unittest.mock import MagicMock, patch

import pytest
from langchain_core.documents import Document

from app.services.rag import bm25_retriever


@pytest.fixture(autouse=True)
def clear_bm25_cache():
    bm25_retriever.create_bm25_index.cache_clear()
    yield
    bm25_retriever.create_bm25_index.cache_clear()


def create_documents():
    return [
        Document(
            page_content="Clinic operating hours and contact information.",
            metadata={
                "document_id": "DOC-01",
                "category": "Clinic Information",
            },
        ),
        Document(
            page_content="Appointment cancellation and refund policy.",
            metadata={
                "document_id": "DOC-04",
                "category": "Refund Policy",
            },
        ),
        Document(
            page_content="Dental insurance coverage and verification.",
            metadata={
                "document_id": "DOC-07",
                "category": "Insurance Information",
            },
        ),
    ]


def mock_bm25_index(documents, scores):
    mock_bm25 = MagicMock()
    mock_bm25.get_scores.return_value = scores

    return mock_bm25, tuple(documents)


def test_tokenize_converts_text_to_lowercase():
    assert bm25_retriever.tokenize("Clinic HOURS Policy") == [
        "clinic",
        "hours",
        "policy",
    ]


def test_tokenize_removes_punctuation():
    assert bm25_retriever.tokenize("Clinic-hours, fees! (policy).") == [
        "clinic",
        "hours",
        "fees",
        "policy",
    ]


def test_tokenize_returns_empty_list_for_empty_text():
    assert bm25_retriever.tokenize("") == []


def test_create_bm25_index_builds_index():
    documents = create_documents()

    with (
        patch(
            "app.services.rag.bm25_retriever.create_document_chunks",
            return_value=documents,
        ),
        patch(
            "app.services.rag.bm25_retriever.BM25Okapi"
        ) as mock_bm25_class,
    ):
        bm25, indexed_documents = bm25_retriever.create_bm25_index()

    assert indexed_documents == tuple(documents)

    mock_bm25_class.assert_called_once_with([
        ["clinic", "operating", "hours", "and", "contact", "information"],
        ["appointment", "cancellation", "and", "refund", "policy"],
        ["dental", "insurance", "coverage", "and", "verification"],
    ])


def test_create_bm25_index_raises_when_no_chunks_exist():
    with patch(
        "app.services.rag.bm25_retriever.create_document_chunks",
        return_value=[],
    ):
        with pytest.raises(
            ValueError,
            match="No policy chunks available for BM25 indexing",
        ):
            bm25_retriever.create_bm25_index()


def test_create_bm25_index_is_cached():
    documents = create_documents()

    with patch(
        "app.services.rag.bm25_retriever.create_document_chunks",
        return_value=documents,
    ) as mock_chunker:
        first_result = bm25_retriever.create_bm25_index()
        second_result = bm25_retriever.create_bm25_index()

    assert first_result is second_result
    mock_chunker.assert_called_once()


def test_empty_query_raises_value_error():
    with pytest.raises(ValueError, match="Search query cannot be empty"):
        bm25_retriever.retrieve_bm25_chunks("")


def test_whitespace_query_raises_value_error():
    with pytest.raises(ValueError, match="Search query cannot be empty"):
        bm25_retriever.retrieve_bm25_chunks("   ")


@pytest.mark.parametrize("k", [0, -1, -5])
def test_invalid_k_raises_value_error(k):
    with pytest.raises(ValueError, match="k must be greater than zero"):
        bm25_retriever.retrieve_bm25_chunks("clinic hours", k=k)


def test_query_without_keyword_tokens_returns_empty():
    documents = create_documents()
    index = mock_bm25_index(documents, [1.0, 0.5, 0.2])

    with patch(
        "app.services.rag.bm25_retriever.create_bm25_index",
        return_value=index,
    ):
        results = bm25_retriever.retrieve_bm25_chunks("!!!")

    assert results == []


def test_results_are_ranked_by_bm25_score():
    documents = create_documents()
    index = mock_bm25_index(documents, [0.2, 0.9, 0.5])

    with patch(
        "app.services.rag.bm25_retriever.create_bm25_index",
        return_value=index,
    ):
        results = bm25_retriever.retrieve_bm25_chunks("policy")

    assert results == [documents[1], documents[2], documents[0]]


def test_category_filter_is_applied():
    documents = create_documents()
    index = mock_bm25_index(documents, [0.9, 0.8, 0.7])

    with patch(
        "app.services.rag.bm25_retriever.create_bm25_index",
        return_value=index,
    ):
        results = bm25_retriever.retrieve_bm25_chunks(
            "policy",
            category="Refund Policy",
        )

    assert results == [documents[1]]


def test_document_id_filter_is_applied():
    documents = create_documents()
    index = mock_bm25_index(documents, [0.9, 0.8, 0.7])

    with patch(
        "app.services.rag.bm25_retriever.create_bm25_index",
        return_value=index,
    ):
        results = bm25_retriever.retrieve_bm25_chunks(
            "policy",
            document_id="DOC-07",
        )

    assert results == [documents[2]]


def test_combined_metadata_filters_are_applied():
    documents = create_documents()
    index = mock_bm25_index(documents, [0.9, 0.8, 0.7])

    with patch(
        "app.services.rag.bm25_retriever.create_bm25_index",
        return_value=index,
    ):
        results = bm25_retriever.retrieve_bm25_chunks(
            "policy",
            category="Refund Policy",
            document_id="DOC-04",
        )

    assert results == [documents[1]]


def test_zero_and_negative_scores_are_excluded():
    documents = create_documents()
    index = mock_bm25_index(documents, [0.0, -0.1, 0.5])

    with patch(
        "app.services.rag.bm25_retriever.create_bm25_index",
        return_value=index,
    ):
        results = bm25_retriever.retrieve_bm25_chunks("policy")

    assert results == [documents[2]]


def test_no_positive_matching_scores_returns_empty():
    documents = create_documents()
    index = mock_bm25_index(documents, [0.0, 0.0, 0.0])

    with patch(
        "app.services.rag.bm25_retriever.create_bm25_index",
        return_value=index,
    ):
        results = bm25_retriever.retrieve_bm25_chunks("unmatched")

    assert results == []


def test_results_respect_requested_top_k():
    documents = create_documents()
    index = mock_bm25_index(documents, [0.9, 0.8, 0.7])

    with patch(
        "app.services.rag.bm25_retriever.create_bm25_index",
        return_value=index,
    ):
        results = bm25_retriever.retrieve_bm25_chunks(
            "policy",
            k=2,
        )

    assert len(results) == 2
    assert results == documents[:2]

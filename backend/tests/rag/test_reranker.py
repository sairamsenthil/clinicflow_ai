from unittest.mock import MagicMock, patch

import pytest
from langchain_core.documents import Document

from app.services.rag import reranker


@pytest.fixture(autouse=True)
def reset_reranker_model():
    original_model = reranker._model
    reranker._model = None
    yield
    reranker._model = original_model


def create_documents():
    return [
        Document(page_content="Clinic operating hours."),
        Document(page_content="Refund and cancellation policy."),
        Document(page_content="Dental insurance information."),
    ]


def test_get_reranker_loads_model():
    with patch(
        "app.services.rag.reranker.CrossEncoder"
    ) as mock_cross_encoder:
        model = reranker.get_reranker()

    mock_cross_encoder.assert_called_once_with(
        reranker.RERANKER_MODEL_NAME,
        device="cpu",
    )
    assert model is mock_cross_encoder.return_value


def test_get_reranker_reuses_cached_model():
    with patch(
        "app.services.rag.reranker.CrossEncoder"
    ) as mock_cross_encoder:
        first_model = reranker.get_reranker()
        second_model = reranker.get_reranker()

    assert first_model is second_model
    mock_cross_encoder.assert_called_once()


def test_empty_query_raises_value_error():
    with pytest.raises(ValueError, match="Query cannot be empty"):
        reranker.rerank_documents("", create_documents())


def test_whitespace_query_raises_value_error():
    with pytest.raises(ValueError, match="Query cannot be empty"):
        reranker.rerank_documents("   ", create_documents())


def test_empty_documents_returns_empty_list():
    with patch(
        "app.services.rag.reranker.get_reranker"
    ) as mock_get_reranker:
        results = reranker.rerank_documents("clinic hours", [])

    assert results == []
    mock_get_reranker.assert_not_called()


def test_reranker_builds_query_document_pairs():
    documents = create_documents()
    mock_model = MagicMock()
    mock_model.predict.return_value = [0.8, 0.5, 0.2]

    with patch(
        "app.services.rag.reranker.get_reranker",
        return_value=mock_model,
    ):
        reranker.rerank_documents("  clinic hours  ", documents)

    mock_model.predict.assert_called_once_with([
        ("clinic hours", "Clinic operating hours."),
        ("clinic hours", "Refund and cancellation policy."),
        ("clinic hours", "Dental insurance information."),
    ])


def test_reranker_sorts_documents_by_descending_score():
    documents = create_documents()
    mock_model = MagicMock()
    mock_model.predict.return_value = [0.2, 0.9, 0.5]

    with patch(
        "app.services.rag.reranker.get_reranker",
        return_value=mock_model,
    ):
        results = reranker.rerank_documents("clinic policy", documents)

    assert [document for document, score in results] == [
        documents[1],
        documents[2],
        documents[0],
    ]
    assert [score for document, score in results] == [0.9, 0.5, 0.2]


def test_reranker_returns_float_scores():
    documents = create_documents()[:2]
    mock_model = MagicMock()
    mock_model.predict.return_value = [1, 0]

    with patch(
        "app.services.rag.reranker.get_reranker",
        return_value=mock_model,
    ):
        results = reranker.rerank_documents("clinic", documents)

    assert all(isinstance(score, float) for document, score in results)
    assert [score for document, score in results] == [1.0, 0.0]


def test_reranker_preserves_document_score_association():
    documents = create_documents()
    mock_model = MagicMock()
    mock_model.predict.return_value = [0.1, 0.9, 0.5]

    with patch(
        "app.services.rag.reranker.get_reranker",
        return_value=mock_model,
    ):
        results = reranker.rerank_documents("clinic", documents)

    assert results[0] == (documents[1], 0.9)
    assert results[1] == (documents[2], 0.5)
    assert results[2] == (documents[0], 0.1)

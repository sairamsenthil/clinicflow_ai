from unittest.mock import patch

import pytest
from langchain_core.documents import Document

from app.services.rag import hybrid_retriever


def create_documents():
    return [
        Document(
            page_content="Clinic operating hours.",
            metadata={"chunk_id": "CHUNK-001", "document_id": "DOC-01"},
        ),
        Document(
            page_content="Refund and cancellation policy.",
            metadata={"chunk_id": "CHUNK-002", "document_id": "DOC-04"},
        ),
        Document(
            page_content="Dental insurance information.",
            metadata={"chunk_id": "CHUNK-003", "document_id": "DOC-07"},
        ),
    ]


def test_rrf_rejects_invalid_k():
    with pytest.raises(ValueError, match="k must be greater than zero"):
        hybrid_retriever.reciprocal_rank_fusion([], [], k=0)


def test_rrf_rejects_negative_weights():
    with pytest.raises(ValueError, match="Retrieval weights cannot be negative"):
        hybrid_retriever.reciprocal_rank_fusion(
            [], [], semantic_weight=-1.0
        )


def test_rrf_rejects_both_weights_zero():
    with pytest.raises(
        ValueError,
        match="At least one retrieval weight must be greater than zero",
    ):
        hybrid_retriever.reciprocal_rank_fusion(
            [], [], semantic_weight=0, bm25_weight=0
        )


def test_rrf_combines_scores_for_matching_chunk_ids():
    documents = create_documents()
    semantic_results = [
        (documents[0], 0.95),
        (documents[1], 0.80),
    ]
    bm25_results = [documents[1], documents[2]]

    results = hybrid_retriever.reciprocal_rank_fusion(
        semantic_results,
        bm25_results,
    )

    assert len(results) == 3
    assert results[0][0] == documents[1]
    assert results[0][1] == pytest.approx(1 / 62 + 0.5 / 61)


def test_rrf_returns_unique_chunks():
    documents = create_documents()

    results = hybrid_retriever.reciprocal_rank_fusion(
        [(documents[0], 0.9), (documents[1], 0.8)],
        [documents[1], documents[2]],
    )

    chunk_ids = [document.metadata["chunk_id"] for document, score in results]

    assert len(chunk_ids) == 3
    assert len(set(chunk_ids)) == 3


def test_rrf_respects_requested_top_k():
    documents = create_documents()

    results = hybrid_retriever.reciprocal_rank_fusion(
        [(documents[0], 0.9), (documents[1], 0.8), (documents[2], 0.7)],
        [],
        k=2,
    )

    assert len(results) == 2


def test_rrf_supports_semantic_only_weighting():
    documents = create_documents()

    results = hybrid_retriever.reciprocal_rank_fusion(
        [(documents[0], 0.9), (documents[1], 0.8)],
        [documents[2]],
        semantic_weight=1.0,
        bm25_weight=0.0,
    )

    assert [document for document, score in results] == documents
    assert results[0][1] > results[1][1] > results[2][1]
    assert results[2][1] == 0

def test_rrf_supports_bm25_only_weighting():
    documents = create_documents()

    results = hybrid_retriever.reciprocal_rank_fusion(
        [(documents[0], 0.9)],
        [documents[1], documents[2]],
        semantic_weight=0.0,
        bm25_weight=1.0,
    )

    assert [document for document, score in results] == documents[1:] + documents[:1]
    assert results[0][1] > results[1][1] > results[2][1]
    assert results[2][1] == 0

def test_rrf_returns_empty_when_both_retrievers_return_no_results():
    assert hybrid_retriever.reciprocal_rank_fusion([], []) == []


def test_hybrid_retriever_rejects_empty_query():
    with pytest.raises(ValueError, match="Search query cannot be empty"):
        hybrid_retriever.retrieve_hybrid_chunks_with_scores("")


def test_hybrid_retriever_rejects_invalid_k():
    with pytest.raises(
        ValueError,
        match="k and candidate_k must be greater than zero",
    ):
        hybrid_retriever.retrieve_hybrid_chunks_with_scores(
            "clinic hours", k=0
        )


def test_hybrid_retriever_rejects_invalid_candidate_k():
    with pytest.raises(
        ValueError,
        match="k and candidate_k must be greater than zero",
    ):
        hybrid_retriever.retrieve_hybrid_chunks_with_scores(
            "clinic hours", candidate_k=0
        )


def test_hybrid_retriever_passes_parameters_to_both_retrievers():
    with (
        patch(
            "app.services.rag.hybrid_retriever.retrieve_policy_chunks_with_scores",
            return_value=[],
        ) as semantic_mock,
        patch(
            "app.services.rag.hybrid_retriever.retrieve_bm25_chunks",
            return_value=[],
        ) as bm25_mock,
    ):
        results = hybrid_retriever.retrieve_hybrid_chunks_with_scores(
            query="refund policy",
            k=2,
            candidate_k=8,
            category="Refund Policy",
            document_id="DOC-04",
        )

    assert results == []

    semantic_mock.assert_called_once_with(
        query="refund policy",
        k=8,
        category="Refund Policy",
        document_id="DOC-04",
    )
    bm25_mock.assert_called_once_with(
        query="refund policy",
        k=8,
        category="Refund Policy",
        document_id="DOC-04",
    )


def test_retrieve_hybrid_chunks_returns_documents_only():
    documents = create_documents()
    scored_results = [(documents[0], 0.03), (documents[1], 0.02)]

    with patch(
        "app.services.rag.hybrid_retriever.retrieve_hybrid_chunks_with_scores",
        return_value=scored_results,
    ):
        results = hybrid_retriever.retrieve_hybrid_chunks(
            "clinic information"
        )

    assert results == documents[:2]

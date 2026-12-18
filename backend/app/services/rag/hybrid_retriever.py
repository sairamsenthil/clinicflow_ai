
from langchain_core.documents import Document

from app.services.rag.retriever import retrieve_policy_chunks_with_scores
from app.services.rag.bm25_retriever import retrieve_bm25_chunks


RRF_CONSTANT = 60
DEFAULT_CANDIDATE_K = 10
DEFAULT_TOP_K = 3

DEFAULT_SEMANTIC_WEIGHT = 1.0
DEFAULT_BM25_WEIGHT = 0.5


def reciprocal_rank_fusion(
    semantic_results: list[tuple[Document, float]],
    bm25_results: list[Document],
    k: int = DEFAULT_TOP_K,
    semantic_weight: float = DEFAULT_SEMANTIC_WEIGHT,
    bm25_weight: float = DEFAULT_BM25_WEIGHT,
) -> list[tuple[Document, float]]:

    if k <= 0:
        raise ValueError("k must be greater than zero.")

    if semantic_weight < 0 or bm25_weight < 0:
        raise ValueError("Retrieval weights cannot be negative.")

    if semantic_weight == 0 and bm25_weight == 0:
        raise ValueError("At least one retrieval weight must be greater than zero.")

    fused_scores: dict[str, float] = {}
    documents: dict[str, Document] = {}

    for rank, (document, _) in enumerate(semantic_results, start=1):
        chunk_id = document.metadata["chunk_id"]

        documents[chunk_id] = document
        fused_scores[chunk_id] = (
            fused_scores.get(chunk_id, 0.0)
            + semantic_weight / (RRF_CONSTANT + rank)
        )

    for rank, document in enumerate(bm25_results, start=1):
        chunk_id = document.metadata["chunk_id"]

        documents[chunk_id] = document
        fused_scores[chunk_id] = (
            fused_scores.get(chunk_id, 0.0)
            + bm25_weight / (RRF_CONSTANT + rank)
        )

    ranked_results = sorted(
        fused_scores.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    return [
        (documents[chunk_id], score)
        for chunk_id, score in ranked_results[:k]
    ]


def retrieve_hybrid_chunks_with_scores(
    query: str,
    k: int = DEFAULT_TOP_K,
    candidate_k: int = DEFAULT_CANDIDATE_K,
    category: str | None = None,
    document_id: str | None = None,
    semantic_weight: float = DEFAULT_SEMANTIC_WEIGHT,
    bm25_weight: float = DEFAULT_BM25_WEIGHT,
) -> list[tuple[Document, float]]:

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if k <= 0 or candidate_k <= 0:
        raise ValueError("k and candidate_k must be greater than zero.")

    semantic_results = retrieve_policy_chunks_with_scores(
        query=query,
        k=candidate_k,
        category=category,
        document_id=document_id,
    )

    bm25_results = retrieve_bm25_chunks(
        query=query,
        k=candidate_k,
        category=category,
        document_id=document_id,
    )

    return reciprocal_rank_fusion(
        semantic_results=semantic_results,
        bm25_results=bm25_results,
        k=k,
        semantic_weight=semantic_weight,
        bm25_weight=bm25_weight,
    )


def retrieve_hybrid_chunks(
    query: str,
    k: int = DEFAULT_TOP_K,
    candidate_k: int = DEFAULT_CANDIDATE_K,
    category: str | None = None,
    document_id: str | None = None,
    semantic_weight: float = DEFAULT_SEMANTIC_WEIGHT,
    bm25_weight: float = DEFAULT_BM25_WEIGHT,
) -> list[Document]:

    results = retrieve_hybrid_chunks_with_scores(
        query=query,
        k=k,
        candidate_k=candidate_k,
        category=category,
        document_id=document_id,
        semantic_weight=semantic_weight,
        bm25_weight=bm25_weight,
    )

    return [document for document, score in results]

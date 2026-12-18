
from langchain_core.documents import Document

from app.services.rag.vector_store import get_vector_store

DEFAULT_TOP_K = 3
MIN_RELEVANCE_SCORE = 0.50


def retrieve_policy_chunks_with_scores(
    query: str,
    k: int = DEFAULT_TOP_K,
    category: str | None = None,
    document_id: str | None = None,
) -> list[tuple[Document, float]]:

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if k <= 0:
        raise ValueError("k must be greater than zero.")

    metadata_filter = {}

    if category:
        metadata_filter["category"] = category

    if document_id:
        metadata_filter["document_id"] = document_id

    vector_store = get_vector_store()

    results = vector_store.similarity_search_with_relevance_scores(
        query=query.strip(),
        k=k,
        filter=metadata_filter if metadata_filter else None,
    )

    return results


def retrieve_policy_chunks(
    query: str,
    k: int = DEFAULT_TOP_K,
    category: str | None = None,
    document_id: str | None = None,
) -> list[Document]:

    results = retrieve_policy_chunks_with_scores(
        query=query,
        k=k,
        category=category,
        document_id=document_id,
    )

    return [document for document, score in results]


def is_retrieval_relevant(
    results: list[tuple[Document, float]],
) -> bool:

    if not results:
        return False

    highest_score = max(score for _, score in results)

    return highest_score >= MIN_RELEVANCE_SCORE

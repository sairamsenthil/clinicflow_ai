
import re
from functools import lru_cache

from rank_bm25 import BM25Okapi
from langchain_core.documents import Document

from app.services.rag.chunker import create_document_chunks


def tokenize(text: str) -> list[str]:
    """Convert text into lowercase keyword tokens."""
    return re.findall(r"\b\w+\b", text.lower())


@lru_cache(maxsize=1)
def create_bm25_index() -> tuple[BM25Okapi, tuple[Document, ...]]:
    """Build and cache the BM25 index from policy chunks."""

    documents = create_document_chunks()

    if not documents:
        raise ValueError("No policy chunks available for BM25 indexing.")

    tokenized_corpus = [
        tokenize(document.page_content)
        for document in documents
    ]

    bm25 = BM25Okapi(tokenized_corpus)

    return bm25, tuple(documents)


def retrieve_bm25_chunks(
    query: str,
    k: int = 3,
    category: str | None = None,
    document_id: str | None = None,
) -> list[Document]:

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if k <= 0:
        raise ValueError("k must be greater than zero.")

    bm25, documents = create_bm25_index()

    query_tokens = tokenize(query)

    if not query_tokens:
        return []

    scores = bm25.get_scores(query_tokens)

    ranked_results = sorted(
        zip(documents, scores),
        key=lambda item: item[1],
        reverse=True,
    )

    results = []

    for document, score in ranked_results:

        metadata = document.metadata

        if category and metadata.get("category") != category:
            continue

        if document_id and metadata.get("document_id") != document_id:
            continue

        if score <= 0:
            continue

        results.append(document)

        if len(results) >= k:
            break

    return results

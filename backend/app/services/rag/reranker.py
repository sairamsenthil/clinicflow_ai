
from sentence_transformers import CrossEncoder
from langchain_core.documents import Document

RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

_model: CrossEncoder | None = None


def get_reranker() -> CrossEncoder:
    """
    Load the cross-encoder once and reuse it.
    """
    global _model

    if _model is None:
        _model = CrossEncoder(
            RERANKER_MODEL_NAME,
            device="cpu",
        )

    return _model


def rerank_documents(
    query: str,
    documents: list[Document],
) -> list[tuple[Document, float]]:
    """
    Rerank retrieved candidate documents using cross-encoder scores.

    Returns:
        Documents sorted by descending relevance score.
    """
    if not query or not query.strip():
        raise ValueError("Query cannot be empty.")

    if not documents:
        return []

    model = get_reranker()

    pairs = [
        (query.strip(), document.page_content)
        for document in documents
    ]

    scores = model.predict(pairs)

    ranked_results = sorted(
        zip(documents, scores),
        key=lambda item: float(item[1]),
        reverse=True,
    )

    return [
        (document, float(score))
        for document, score in ranked_results
    ]

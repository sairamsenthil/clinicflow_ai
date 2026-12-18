
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

from app.core.config import settings
from app.services.rag.chunker import create_document_chunks


COLLECTION_NAME = "smilecare_clinic_policies"


def create_embedding_model() -> OllamaEmbeddings:
    """Initialize the local Ollama embedding model."""

    return OllamaEmbeddings(
        model=settings.OLLAMA_EMBEDDING_MODEL,
        base_url=settings.OLLAMA_BASE_URL,
    )


def get_vector_store() -> Chroma:
    """Connect to the persistent ChromaDB collection."""

    embeddings = create_embedding_model()

    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=settings.CHROMA_PERSIST_DIRECTORY,
        collection_metadata={"hnsw:space": "cosine"},
    )


def index_policy_chunks() -> Chroma:
    """
    Generate embeddings and index policy chunks.

    Existing chunks for the registered documents are deleted
    before re-indexing to prevent stale chunks and duplicates.

    This is a development ingestion workflow. We will introduce
    safer versioned ingestion for production later.
    """

    chunks = create_document_chunks()

    if not chunks:
        raise ValueError("No policy chunks available for indexing.")

    vector_store = get_vector_store()

    document_ids = {
        chunk.metadata["document_id"]
        for chunk in chunks
    }

    # Remove previous versions of these documents.
    for document_id in document_ids:
        vector_store.delete(
            where={"document_id": document_id}
        )

    chunk_ids = [
        chunk.metadata["chunk_id"]
        for chunk in chunks
    ]

    vector_store.add_documents(
        documents=chunks,
        ids=chunk_ids,
    )

    return vector_store

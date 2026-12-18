
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

from app.services.rag.pdf_loader import extract_pdf_documents

CHUNK_SIZE = 700
CHUNK_OVERLAP = 100


def create_text_splitter() -> RecursiveCharacterTextSplitter:
    """
    Create a recursive character-based text splitter.
    """

    return RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
        add_start_index=True,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            "",
        ],
    )


def create_document_chunks() -> list[Document]:
    """
    Extract PDFs and split their page documents into chunks.

    Original metadata is preserved on every chunk.
    """

    documents = extract_pdf_documents()

    splitter = create_text_splitter()

    chunks = splitter.split_documents(documents)

    for chunk_index, chunk in enumerate(chunks):
        chunk.metadata["chunk_id"] = f"CHUNK-{chunk_index + 1:05d}"

    return chunks

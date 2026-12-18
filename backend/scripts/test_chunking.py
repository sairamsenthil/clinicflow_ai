
from collections import Counter

from app.services.rag.chunker import (
    create_document_chunks,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
)


def main():
    print("\nStarting document chunking test...\n")

    chunks = create_document_chunks()

    if not chunks:
        print("ERROR: No chunks were generated.")
        return

    document_counts = Counter(
        chunk.metadata["document_id"]
        for chunk in chunks
    )

    chunk_sizes = [
        len(chunk.page_content)
        for chunk in chunks
    ]

    print("=" * 65)
    print("CHUNKING REPORT")
    print("=" * 65)

    print(f"\nConfigured chunk size     : {CHUNK_SIZE}")
    print(f"Configured chunk overlap  : {CHUNK_OVERLAP}")
    print(f"Total chunks generated    : {len(chunks)}")
    print(f"Smallest chunk            : {min(chunk_sizes)}")
    print(f"Largest chunk             : {max(chunk_sizes)}")
    print(f"Average chunk size        : {sum(chunk_sizes) / len(chunk_sizes):.2f}")

    print("\nCHUNKS PER DOCUMENT")
    print("-" * 65)

    for document_id, count in sorted(document_counts.items()):
        print(f"{document_id}: {count} chunks")

    print("\nMETADATA VALIDATION")
    print("-" * 65)

    required_fields = {
        "document_id",
        "title",
        "category",
        "version",
        "effective_date",
        "status",
        "source",
        "page_number",
        "start_index",
        "chunk_id",
    }

    for index, chunk in enumerate(chunks, start=1):

        missing_fields = required_fields - set(chunk.metadata)

        if missing_fields:
            raise ValueError(
                f"Chunk {index} is missing metadata: {missing_fields}"
            )

        if not chunk.page_content.strip():
            raise ValueError(f"Chunk {index} contains empty text.")

    chunk_ids = [
        chunk.metadata["chunk_id"]
        for chunk in chunks
    ]

    if len(chunk_ids) != len(set(chunk_ids)):
        raise ValueError("Duplicate chunk IDs detected.")

    print("All required metadata fields are present.")
    print("No empty chunks detected.")
    print("All chunk IDs are unique.")

    print("\nSAMPLE CHUNKS")
    print("=" * 65)

    for chunk in chunks[:3]:
        print(f"\nChunk ID : {chunk.metadata['chunk_id']}")
        print(f"Document : {chunk.metadata['document_id']}")
        print(f"Page     : {chunk.metadata['page_number']}")
        print(f"Start    : {chunk.metadata['start_index']}")
        print(f"Length   : {len(chunk.page_content)}")
        print("\nContent:")
        print(chunk.page_content[:400])
        print("-" * 65)

    print("\nSUCCESS: Chunking test completed.")


if __name__ == "__main__":
    main()

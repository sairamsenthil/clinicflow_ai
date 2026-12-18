from app.services.rag.vector_store import get_vector_store


DOCUMENT_IDS = ["DOC-03", "DOC-04", "DOC-06", "DOC-07", "DOC-08", "DOC-09"]


def main():
    vector_store = get_vector_store()

    for document_id in DOCUMENT_IDS:
        results = vector_store.get(
            where={"document_id": document_id},
            include=["documents", "metadatas"],
        )

        chunks = list(zip(results["documents"], results["metadatas"]))
        chunks.sort(key=lambda item: item[1].get("chunk_id", ""))

        print("\n" + "=" * 100)
        print(f"DOCUMENT: {document_id} | TOTAL CHUNKS: {len(chunks)}")
        print("=" * 100)

        for content, metadata in chunks:
            print(f"\nCHUNK ID: {metadata.get('chunk_id')}")
            print(f"PAGE: {metadata.get('page_number')}")
            print("-" * 70)
            print(content)


if __name__ == "__main__":
    main()
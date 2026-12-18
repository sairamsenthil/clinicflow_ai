
from app.services.rag.vector_store import (
    index_policy_chunks,
    get_vector_store,
)


def main():
    print("Starting policy indexing...\n")

    # Generate embeddings and index all policy chunks.
    vector_store = index_policy_chunks()

    # Verify the indexed record count.
    stored_data = vector_store.get()
    indexed_count = len(stored_data["ids"])

    print(f"Indexed chunks: {indexed_count}")

    # Verify metadata.
    if stored_data["metadatas"]:
        print("\nSample metadata:")
        print(stored_data["metadatas"][0])

    # Reopen the collection to verify persistence.
    print("\nVerifying persistence...")

    reopened_store = get_vector_store()
    reopened_data = reopened_store.get()

    persisted_count = len(reopened_data["ids"])
    print(f"Persisted chunks: {persisted_count}")

    # Test semantic similarity search.
    print("\nTesting semantic similarity search...")

    results = reopened_store.similarity_search(
        "What are the clinic opening hours?",
        k=3,
    )

    for index, document in enumerate(results, start=1):
        print(f"\nResult {index}")
        print(f"Document: {document.metadata.get('document_id')}")
        print(f"Title: {document.metadata.get('title')}")
        print(f"Page: {document.metadata.get('page_number')}")
        print(f"Content: {document.page_content[:300]}")

    # Final validation.
    assert indexed_count == 86, (
        f"Expected 86 chunks, found {indexed_count}"
    )

    assert persisted_count == 86, (
        f"Expected 86 persisted chunks, found {persisted_count}"
    )

    assert len(results) == 3, (
        f"Expected 3 search results, found {len(results)}"
    )

    print("\nSUCCESS: Vector store indexing and verification completed.")


if __name__ == "__main__":
    main()

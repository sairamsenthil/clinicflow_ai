
from app.services.rag.vector_store import get_vector_store


CHUNK_IDS = [
    "CHUNK-00078",
    "CHUNK-00080",
    "CHUNK-00079",
    "CHUNK-00019",
    "CHUNK-00013",
]


def inspect_chunks():
    vector_store = get_vector_store()

    print("\n" + "=" * 100)
    print("AUTHORITY CANDIDATE INSPECTION")
    print("=" * 100)

    for chunk_id in CHUNK_IDS:
        result = vector_store.get(
            where={"chunk_id": chunk_id},
            include=["documents", "metadatas"],
        )

        if not result["ids"]:
            print(f"\n{chunk_id}: NOT FOUND")
            continue

        print(f"\nCHUNK: {chunk_id}")
        print("-" * 100)

        metadata = result["metadatas"][0]
        print("DOCUMENT:", metadata.get("document_id"))
        print("TITLE:", metadata.get("title"))
        print("PAGE:", metadata.get("page_number"))
        print("\nCONTENT:")
        print(result["documents"][0])


if __name__ == "__main__":
    inspect_chunks()


from app.services.rag.hybrid_retriever import (
    retrieve_hybrid_chunks_with_scores,
)


TEST_QUERIES = [
    "What are the clinic operating hours?",
    "What is the refund processing time?",
    "DOC-04 refund policy",
    "Who is Dr. Priya Sharma?",
    "How much does orthodontic treatment cost?",
    "What is the cancellation policy?",
    "How early should patients arrive?",
    "Does the clinic accept dental insurance?",
]


def main():

    for index, query in enumerate(TEST_QUERIES, start=1):

        results = retrieve_hybrid_chunks_with_scores(
            query=query,
            k=3,
            candidate_k=10,
        )

        print("\n" + "=" * 75)
        print(f"TEST {index}")
        print(f"QUERY: {query}")

        if not results:
            print("No matching documents.")
            continue

        for rank, (document, score) in enumerate(results, start=1):

            metadata = document.metadata

            print(f"\nRank: {rank}")
            print(f"RRF Score: {score:.6f}")
            print(f"Chunk ID: {metadata.get('chunk_id')}")
            print(f"Document: {metadata.get('document_id')}")
            print(f"Page: {metadata.get('page_number')}")
            print(f"Title: {metadata.get('title')}")
            print(f"Content: {document.page_content[:250]}")


if __name__ == "__main__":
    main()

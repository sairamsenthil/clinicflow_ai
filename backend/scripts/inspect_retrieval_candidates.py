
from app.services.rag.retriever import retrieve_policy_chunks_with_scores


TEST_CASES = [
    {
        "name": "Cancellation policy",
        "question": "What is the cancellation policy?",
    },
    {
        "name": "Orthodontic dentist",
        "question": "Which dentist provides orthodontic treatment?",
    },
    {
        "name": "Dental emergency",
        "question": "What should I do during a dental emergency?",
    },
]


def inspect_candidates():
    for case in TEST_CASES:
        print("\n" + "=" * 100)
        print(f"QUESTION: {case['name']}")
        print(f"QUERY: {case['question']}")
        print("=" * 100)

        results = retrieve_policy_chunks_with_scores(
            query=case["question"],
            k=3,
        )

        for rank, (document, score) in enumerate(
            results,
            start=1,
        ):
            metadata = document.metadata

            print(f"\nRANK: {rank}")
            print(f"CHUNK ID: {metadata.get('chunk_id')}")
            print(f"DOCUMENT: {metadata.get('document_id')}")
            print(f"PAGE: {metadata.get('page_number')}")
            print(f"SCORE: {score:.4f}")
            print("-" * 80)
            print(document.page_content)


if __name__ == "__main__":
    inspect_candidates()

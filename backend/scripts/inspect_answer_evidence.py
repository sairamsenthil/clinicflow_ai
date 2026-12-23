
from app.services.rag.retriever import retrieve_policy_chunks_with_scores


TEST_QUESTIONS = [
    "Who provides orthodontic treatment?",
    "How early should I arrive before my appointment?",
    "Does the clinic accept dental insurance?",
]


def main():
    for question in TEST_QUESTIONS:
        print("\n" + "=" * 100)
        print(f"QUESTION: {question}")
        print("=" * 100)

        results = retrieve_policy_chunks_with_scores(
            query=question,
            k=3,
        )

        for rank, (document, score) in enumerate(results, start=1):
            metadata = document.metadata

            print(f"\nRANK: {rank}")
            print(f"RELEVANCE SCORE: {score:.4f}")
            print(f"DOCUMENT: {metadata.get('document_id')}")
            print(f"TITLE: {metadata.get('title')}")
            print(f"PAGE: {metadata.get('page_number')}")
            print("-" * 80)
            print(document.page_content)


if __name__ == "__main__":
    main()


from app.services.rag.retriever import (
    retrieve_policy_chunks_with_scores,
    is_retrieval_relevant,
    MIN_RELEVANCE_SCORE,
)

TEST_QUERIES = [
    "What are the clinic operating hours?",
    "How much does a general consultation cost?",
    "What is the refund processing time?",
    "Who provides orthodontic treatment?",
    "Does the clinic provide free cosmetic dental surgery?",
    "Who won the FIFA World Cup in 2018?",
    "How do I repair a laptop motherboard?",
    "Explain how neural networks work.",
    "What is the capital of Japan?",
    "How can I cook vegetable biryani?",
]


def main():
    print(f"Relevance threshold: {MIN_RELEVANCE_SCORE}")

    for query in TEST_QUERIES:
        results = retrieve_policy_chunks_with_scores(
            query=query,
            k=3,
        )

        relevant = is_retrieval_relevant(results)

        print("\n" + "=" * 70)
        print(f"QUESTION: {query}")

        if results:
            print(f"Top score: {results[0][1]:.4f}")
        else:
            print("Top score: No results")

        print(
            "RETRIEVAL STATUS:",
            "RELEVANT" if relevant else "LOW RELEVANCE",
        )


if __name__ == "__main__":
    main()


from app.services.rag.vector_store import get_vector_store


TEST_QUERIES = [
    # Supported policy questions
    "When does the dental clinic open?",
    "What time does the clinic close on Saturdays?",
    "Tell me the price of an orthodontic consultation.",
    "How many days does an approved refund take?",
    "Who is the orthodontics specialist?",
    "How early must patients arrive?",
    "What happens if I cancel my appointment?",
    "Which insurance documents should I bring?",

    # Related questions without sufficient policy evidence
    "Does the clinic provide free cosmetic dental surgery?",
    "Does the clinic offer pediatric dentistry?",
    "Does the clinic accept every insurance provider?",
    "Can I get a refund immediately after cancellation?",
    "Is a particular appointment slot available tomorrow?",
    "Does the clinic provide dental implants?",

    # Completely unrelated questions
    "Who won the FIFA World Cup in 2018?",
    "How do I repair a laptop motherboard?",
    "Explain how neural networks work.",
    "What is the capital of Japan?",
    "How can I cook vegetable biryani?",
]


def main():
    vector_store = get_vector_store()

    for query in TEST_QUERIES:
        print("\n" + "=" * 75)
        print(f"QUERY: {query}")

        results = vector_store.similarity_search_with_relevance_scores(
            query=query,
            k=3,
        )

        for rank, (document, score) in enumerate(results, start=1):
            metadata = document.metadata

            print(f"\nRank: {rank}")
            print(f"Relevance score: {score:.4f}")
            print(f"Document: {metadata.get('document_id')}")
            print(f"Page: {metadata.get('page_number')}")
            print(f"Content: {document.page_content[:250]}")

if __name__ == "__main__":
    main()

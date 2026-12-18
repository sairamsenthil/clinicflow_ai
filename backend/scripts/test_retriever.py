
from app.services.rag.retriever import retrieve_policy_chunks


TEST_QUESTIONS = [
    "What are the clinic opening hours?",
    "How much does a general dental consultation cost?",
    "What is the cancellation policy?",
    "Can I get a refund after cancelling my appointment?",
    "How early should I arrive before my appointment?",
    "Which dentist provides orthodontic treatment?",
    "Does the clinic accept dental insurance?",
    "What should I do during a dental emergency?",
]


def test_general_retrieval():
    print("\n========== GENERAL RETRIEVAL ==========")

    for question in TEST_QUESTIONS:
        print(f"\nQuestion: {question}")

        results = retrieve_policy_chunks(
            query=question,
            k=3,
        )

        if not results:
            print("No results found.")
            continue

        for rank, document in enumerate(results, start=1):
            print(f"\nResult {rank}")
            print(f"Document ID: {document.metadata.get('document_id')}")
            print(f"Title: {document.metadata.get('title')}")
            print(f"Category: {document.metadata.get('category')}")
            print(f"Page: {document.metadata.get('page_number')}")
            print(f"Content: {document.page_content[:250]}")


def test_metadata_filtering():
    print("\n========== METADATA FILTERING ==========")

    question = "What is the cancellation policy?"

    results = retrieve_policy_chunks(
        query=question,
        k=3,
        document_id="DOC-03",
    )

    print(f"\nQuestion: {question}")
    print("Filter: DOC-03")

    for rank, document in enumerate(results, start=1):
        print(f"\nResult {rank}")
        print(f"Document ID: {document.metadata.get('document_id')}")
        print(f"Content: {document.page_content[:250]}")

        assert document.metadata.get("document_id") == "DOC-03", (
            "Metadata filtering returned an unexpected document."
        )

    print("\nMetadata filtering validation passed.")


if __name__ == "__main__":
    test_general_retrieval()
    test_metadata_filtering()

    print("\nSUCCESS: Retrieval tests completed.")

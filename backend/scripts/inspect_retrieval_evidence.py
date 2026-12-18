
from app.services.rag.retriever import retrieve_policy_chunks_with_scores


EVALUATION_CASES = [
    {
        "question": "What are the clinic opening hours?",
        "expected_document": "DOC-01",
    },
    {
        "question": "How much does a general dental consultation cost?",
        "expected_document": "DOC-02",
    },
    {
        "question": "What is the cancellation policy?",
        "expected_document": "DOC-03",
    },
    {
        "question": "Can I get a refund after cancelling my appointment?",
        "expected_document": "DOC-04",
    },
    {
        "question": "How early should I arrive before my appointment?",
        "expected_document": "DOC-08",
    },
    {
        "question": "Which dentist provides orthodontic treatment?",
        "expected_document": "DOC-06",
    },
    {
        "question": "Does the clinic accept dental insurance?",
        "expected_document": "DOC-07",
    },
    {
        "question": "What should I do during a dental emergency?",
        "expected_document": "DOC-09",
    },
]


def main():

    for index, case in enumerate(EVALUATION_CASES, start=1):

        results = retrieve_policy_chunks_with_scores(
            query=case["question"],
            k=5,
        )

        print("\n" + "=" * 100)
        print(f"TEST {index}")
        print(f"QUESTION: {case['question']}")
        print(f"EXPECTED DOCUMENT: {case['expected_document']}")
        print("=" * 100)

        for rank, (document, score) in enumerate(results, start=1):

            metadata = document.metadata

            print(f"\nRANK: {rank}")
            print(f"CHUNK ID: {metadata.get('chunk_id')}")
            print(f"DOCUMENT: {metadata.get('document_id')}")
            print(f"PAGE: {metadata.get('page_number')}")
            print(f"RELEVANCE SCORE: {score:.4f}")
            print("-" * 70)
            print(document.page_content)


if __name__ == "__main__":
    main()

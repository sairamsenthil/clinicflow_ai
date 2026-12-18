
from app.services.rag.retriever import retrieve_policy_chunks


QUESTIONS = [
    "What does the policy say about refund processing time?",
    "What timezone is specified for clinic operating hours?",
    "What are the conditions for a full refund?",
]


def main():
    for question in QUESTIONS:
        print("\n" + "=" * 70)
        print(f"QUESTION: {question}")

        documents = retrieve_policy_chunks(
            query=question,
            k=5,
        )

        for index, document in enumerate(documents, start=1):
            metadata = document.metadata

            print(f"\nRESULT {index}")
            print(f"Document: {metadata.get('document_id')}")
            print(f"Title: {metadata.get('title')}")
            print(f"Page: {metadata.get('page_number')}")
            print("-" * 50)
            print(document.page_content)


if __name__ == "__main__":
    main()

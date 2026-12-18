from app.services.rag.answer_generator import generate_policy_answer


TEST_QUESTIONS = [
    # Supported policy questions
    "What are the clinic operating hours?",
    "How much does a general consultation cost?",
    "What is the refund processing time?",
    "Who provides orthodontic treatment?",
    "How early should I arrive before my appointment?",
    "Does the clinic accept dental insurance?",

    # Related but unsupported questions
    "Does the clinic provide free cosmetic dental surgery?",
    "Does the clinic provide pediatric dentistry?",

    # Unrelated questions
    "Who won the FIFA World Cup in 2018?",
    "How do I repair a laptop motherboard?",
]

def main():
    for index, question in enumerate(TEST_QUESTIONS, start=1):
        print("\n" + "=" * 80)
        print(f"TEST {index}")
        print(f"QUESTION: {question}")

        try:
            result = generate_policy_answer(question=question, k=3)

            print("\nANSWER:")
            print(result["answer"])

            print("\nSOURCES:")

            if result["sources"]:
                for source in result["sources"]:
                    print(
                        f"- {source['document_id']} | "
                        f"{source['title']} | "
                        f"Page {source['page_number']}"
                    )
            else:
                print("No sources returned.")

        except Exception as error:
            print(f"\nERROR: {type(error).__name__}: {error}")

    print("\n" + "=" * 80)
    print("ANSWER GENERATION TESTS COMPLETED")


if __name__ == "__main__":
    main()
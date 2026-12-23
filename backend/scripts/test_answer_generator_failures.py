
from unittest.mock import Mock, patch

from langchain_core.documents import Document

from app.services.rag.answer_generator import generate_policy_answer


MODULE = "app.services.rag.answer_generator"


def create_test_document():
    return Document(
        page_content="SmileCare clinic policy test content.",
        metadata={
            "document_id": "DOC-01",
            "title": "Clinic Information",
            "page_number": 1,
        },
    )


def run_test(name, mock_chain):
    document = create_test_document()

    with (
        patch(
            f"{MODULE}.retrieve_policy_chunks_with_scores",
            return_value=[(document, 0.85)],
        ),
        patch(
            f"{MODULE}.is_retrieval_relevant",
            return_value=True,
        ),
        patch(
            f"{MODULE}.create_answer_chain",
            return_value=mock_chain,
        ),
    ):
        result = generate_policy_answer(
            "What are the clinic opening hours?"
        )

    print(f"\nTEST: {name}")
    print("Generation status:", result.get("generation_status"))
    print("Answer:", result["answer"])
    print("Sources:", result["sources"])

    return result


def main():
    # Test 1: Model invocation raises an exception
    failing_chain = Mock()
    failing_chain.invoke.side_effect = RuntimeError(
        "Simulated Ollama connection failure"
    )

    exception_result = run_test(
        "Model invocation exception",
        failing_chain,
    )

    assert exception_result["generation_status"] == "failed"
    assert exception_result["sources"] == []

    # Test 2: Model returns an empty response
    empty_chain = Mock()
    empty_chain.invoke.return_value = "   "

    empty_result = run_test(
        "Empty model response",
        empty_chain,
    )

    assert empty_result["generation_status"] == "empty_response"
    assert empty_result["sources"] == []

    print("\nAll failure-handling tests passed.")


if __name__ == "__main__":
    main()


from langchain_core.documents import Document

from app.services.rag.answer_generator import validate_citations


def main():
    documents = [
        Document(
            page_content="Clinic operates Monday to Friday.",
            metadata={
                "document_id": "DOC-01",
                "page_number": 2,
                "title": "Clinic Information",
            },
        ),
        Document(
            page_content="Consultation fee is Rs. 500.",
            metadata={
                "document_id": "DOC-02",
                "page_number": 1,
                "title": "Consultation Fees",
            },
        ),
    ]

    test_cases = [
        {
            "name": "Valid citation",
            "answer": (
                "The clinic operates Monday to Friday "
                "[Source: DOC-01 | Page: 2]"
            ),
            "expected": True,
        },
        {
            "name": "Fabricated document",
            "answer": (
                "The clinic operates daily "
                "[Source: DOC-99 | Page: 2]"
            ),
            "expected": False,
        },
        {
            "name": "Fabricated page",
            "answer": (
                "The clinic operates daily "
                "[Source: DOC-01 | Page: 99]"
            ),
            "expected": False,
        },
        {
            "name": "Missing citation",
            "answer": "The clinic operates Monday to Friday.",
            "expected": False,
        },
        {
            "name": "Mixed valid and invalid citations",
            "answer": (
                "The clinic operates Monday to Friday "
                "[Source: DOC-01 | Page: 2]. "
                "It operates 24 hours "
                "[Source: DOC-99 | Page: 5]."
            ),
            "expected": False,
        },
        {
            "name": "Malformed page number",
            "answer": (
                "The clinic operates Monday to Friday "
                "[Source: DOC-01 | Page: two]"
            ),
            "expected": False,
        },
        {
            "name": "Incomplete citation",
            "answer": (
                "The clinic operates Monday to Friday "
                "[Source: DOC-01 | Page:"
            ),
            "expected": False,
        },
        {
            "name": "Valid citation mixed with malformed citation",
            "answer": (
                "The clinic operates Monday to Friday "
                "[Source: DOC-01 | Page: 2]. "
                "It operates 24 hours "
                "[Source: DOC-01 | Page: abc]"
            ),
            "expected": False,
        },
    ]

    passed = 0

    for index, test in enumerate(test_cases, start=1):
        result = validate_citations(
            answer=test["answer"],
            documents=documents,
        )

        actual = result["is_valid"]
        expected = test["expected"]

        success = actual == expected

        if success:
            passed += 1

        print("\n" + "=" * 65)
        print(f"TEST {index}: {test['name']}")
        print(f"Expected: {expected}")
        print(f"Actual:   {actual}")
        print(f"Result:   {'PASS' if success else 'FAIL'}")
        print(f"Valid citations: {result['valid_citations']}")
        print(f"Invalid citations: {result['invalid_citations']}")
        print(f"Malformed citations: {result['malformed_citations']}")

    print("\n" + "=" * 65)
    print(f"CITATION VALIDATION: {passed}/{len(test_cases)} PASSED")

    if passed != len(test_cases):
        raise AssertionError("Some citation validation tests failed.")


if __name__ == "__main__":
    main()

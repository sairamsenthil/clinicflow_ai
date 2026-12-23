
import re

from app.services.rag.answer_generator import generate_policy_answer
from scripts.answer_quality_cases import ANSWER_QUALITY_CASES


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9₹]+", " ", text)
    return " ".join(text.split())


def contains_any(answer: str, alternatives: list[str]) -> bool:
    normalized_alternatives = [
        normalize(phrase) for phrase in alternatives
    ]

    return any(
        phrase in answer
        for phrase in normalized_alternatives
    )


def evaluate_case(case: dict) -> dict:
    result = generate_policy_answer(
        question=case["question"],
        k=3,
    )

    answer = normalize(result["answer"])

    required_results = [
        {
            "alternatives": alternatives,
            "passed": contains_any(answer, alternatives),
        }
        for alternatives in case["required_concepts"]
    ]

    forbidden_results = [
        {
            "alternatives": alternatives,
            "detected": contains_any(answer, alternatives),
        }
        for alternatives in case["forbidden_concepts"]
    ]

    return {
        "question": case["question"],
        "answer": result["answer"],
        "generation_status": result.get(
            "generation_status", "not_specified"
        ),
        "sources": result.get("sources", []),
        "required_results": required_results,
        "forbidden_results": forbidden_results,
        "citation_valid": result.get(
            "citation_validation", {}
        ).get("is_valid"),
    }


def main():
    total_required = 0
    required_passed = 0

    total_forbidden = 0
    forbidden_avoided = 0

    for index, case in enumerate(ANSWER_QUALITY_CASES, start=1):
        evaluation = evaluate_case(case)

        total_required += len(evaluation["required_results"])
        required_passed += sum(
            item["passed"]
            for item in evaluation["required_results"]
        )

        total_forbidden += len(evaluation["forbidden_results"])
        forbidden_avoided += sum(
            not item["detected"]
            for item in evaluation["forbidden_results"]
        )

        print("\n" + "=" * 90)
        print(f"TEST {index}: {evaluation['question']}")
        print("=" * 90)

        print("\nGENERATED ANSWER:")
        print(evaluation["answer"])

        print("\nREQUIRED CONCEPTS:")
        for item in evaluation["required_results"]:
            status = "PASS" if item["passed"] else "FAIL"
            print(f"[{status}] {' OR '.join(item['alternatives'])}")

        print("\nFORBIDDEN CONCEPTS:")
        for item in evaluation["forbidden_results"]:
            status = "FAIL" if item["detected"] else "PASS"
            print(f"[{status}] {' OR '.join(item['alternatives'])}")

        print("\nGENERATION STATUS:", evaluation["generation_status"])
        print("CITATION VALID:", evaluation["citation_valid"])

        print("\nSOURCES:")
        for source in evaluation["sources"]:
            print(
                f"- {source['document_id']} | "
                f"{source['title']} | "
                f"Page {source['page_number']}"
            )

    required_score = (
        required_passed / total_required * 100
        if total_required else 0
    )

    forbidden_score = (
        forbidden_avoided / total_forbidden * 100
        if total_forbidden else 100
    )

    print("\n" + "=" * 90)
    print("ANSWER QUALITY EVALUATION SUMMARY")
    print("=" * 90)

    print(
        f"Required concept coverage: "
        f"{required_passed}/{total_required} "
        f"({required_score:.2f}%)"
    )

    print(
        f"Forbidden concept avoidance: "
        f"{forbidden_avoided}/{total_forbidden} "
        f"({forbidden_score:.2f}%)"
    )


if __name__ == "__main__":
    main()

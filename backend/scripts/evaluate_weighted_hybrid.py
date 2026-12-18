
from app.services.rag.hybrid_retriever import (
    retrieve_hybrid_chunks_with_scores,
)


EVALUATION_CASES = [
    {"question": "What are the clinic opening hours?", "expected_document": "DOC-01"},
    {"question": "How much does a general dental consultation cost?", "expected_document": "DOC-02"},
    {"question": "What is the cancellation policy?", "expected_document": "DOC-03"},
    {"question": "Can I get a refund after cancelling my appointment?", "expected_document": "DOC-04"},
    {"question": "How early should I arrive before my appointment?", "expected_document": "DOC-08"},
    {"question": "Which dentist provides orthodontic treatment?", "expected_document": "DOC-06"},
    {"question": "Does the clinic accept dental insurance?", "expected_document": "DOC-07"},
    {"question": "What should I do during a dental emergency?", "expected_document": "DOC-09"},
]


CONFIGURATIONS = [
    {"name": "A: Semantic 1.0 / BM25 0.25", "semantic": 1.0, "bm25": 0.25},
    {"name": "B: Semantic 1.0 / BM25 0.50", "semantic": 1.0, "bm25": 0.50},
    {"name": "C: Semantic 1.0 / BM25 0.75", "semantic": 1.0, "bm25": 0.75},
]


def evaluate_configuration(configuration):

    hits = 0
    reciprocal_ranks = []

    print("\n" + "=" * 80)
    print(f"CONFIGURATION: {configuration['name']}")
    print("=" * 80)

    for index, case in enumerate(EVALUATION_CASES, start=1):

        results = retrieve_hybrid_chunks_with_scores(
            query=case["question"],
            k=3,
            candidate_k=10,
            semantic_weight=configuration["semantic"],
            bm25_weight=configuration["bm25"],
        )

        retrieved_ids = [
            document.metadata.get("document_id")
            for document, score in results
        ]

        expected = case["expected_document"]

        if expected in retrieved_ids:
            hits += 1
            rank = retrieved_ids.index(expected) + 1
            reciprocal_ranks.append(1 / rank)
            result_status = f"HIT at rank {rank}"
        else:
            reciprocal_ranks.append(0)
            result_status = "MISS"

        print(f"\nTest {index}: {case['question']}")
        print(f"Expected: {expected}")
        print(f"Retrieved: {retrieved_ids}")
        print(f"Result: {result_status}")

    total = len(EVALUATION_CASES)

    hit_rate = hits / total
    mrr = sum(reciprocal_ranks) / total

    print("\nMETRICS")
    print(f"HitRate@3: {hit_rate:.3f}")
    print(f"MRR@3: {mrr:.3f}")

    return {
        "name": configuration["name"],
        "hit_rate": hit_rate,
        "mrr": mrr,
    }


def main():

    results = []

    for configuration in CONFIGURATIONS:
        results.append(evaluate_configuration(configuration))

    print("\n" + "=" * 80)
    print("WEIGHTED HYBRID COMPARISON")
    print("=" * 80)

    print(f"{'Configuration':<38} {'HitRate@3':<12} {'MRR@3':<10}")
    print("-" * 60)

    for result in results:
        print(
            f"{result['name']:<38} "
            f"{result['hit_rate']:<12.3f} "
            f"{result['mrr']:<10.3f}"
        )


if __name__ == "__main__":
    main()

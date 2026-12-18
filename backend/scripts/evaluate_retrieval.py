from app.services.rag.retriever import retrieve_policy_chunks
from app.services.rag.bm25_retriever import retrieve_bm25_chunks
from app.services.rag.hybrid_retriever import retrieve_hybrid_chunks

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


TOP_K = 3
HYBRID_CANDIDATE_K = 10


def evaluate_retriever(name, retrieve_function):
    hits = 0
    reciprocal_ranks = []

    print(f"\n{'=' * 80}")
    print(f"RETRIEVER: {name}")
    print("=" * 80)

    for index, case in enumerate(EVALUATION_CASES, start=1):

        question = case["question"]
        expected = case["expected_document"]

        results = retrieve_function(question)

        retrieved_ids = [
            document.metadata.get("document_id")
            for document in results
        ]

        print(f"\nTest {index}")
        print(f"Question: {question}")
        print(f"Expected: {expected}")
        print(f"Retrieved: {retrieved_ids}")

        if expected in retrieved_ids:
            rank = retrieved_ids.index(expected) + 1

            hits += 1
            reciprocal_ranks.append(1 / rank)

            print(f"Result: HIT at rank {rank}")

        else:
            reciprocal_ranks.append(0)
            print("Result: MISS")

    total = len(EVALUATION_CASES)

    hit_rate = hits / total
    mrr = sum(reciprocal_ranks) / total

    # Each evaluation case has exactly one expected relevant document.
    # Therefore Recall@K equals HitRate@K for this dataset.
    recall = hit_rate

    metrics = {
        "hits": hits,
        "total": total,
        "hit_rate": hit_rate,
        "mrr": mrr,
        "recall": recall,
    }

    print(f"\n{name} FINAL METRICS")
    print(f"Successful hits: {hits}/{total}")
    print(f"HitRate@{TOP_K}: {hit_rate:.3f}")
    print(f"MRR@{TOP_K}: {mrr:.3f}")
    print(f"Recall@{TOP_K}: {recall:.3f}")

    return metrics


def main():

    semantic_metrics = evaluate_retriever(
        name="SEMANTIC SEARCH",
        retrieve_function=lambda query: retrieve_policy_chunks(
            query=query,
            k=TOP_K,
        ),
    )

    bm25_metrics = evaluate_retriever(
        name="BM25 SEARCH",
        retrieve_function=lambda query: retrieve_bm25_chunks(
            query=query,
            k=TOP_K,
        ),
    )

    hybrid_metrics = evaluate_retriever(
        name="HYBRID SEARCH (RRF)",
        retrieve_function=lambda query: retrieve_hybrid_chunks(
            query=query,
            k=TOP_K,
            candidate_k=HYBRID_CANDIDATE_K,
        ),
    )

    print("\n" + "=" * 80)
    print("FINAL RETRIEVAL COMPARISON")
    print("=" * 80)

    print(
        f"{'Retriever':<20}"
        f"{'HitRate@3':<15}"
        f"{'MRR@3':<12}"
        f"{'Recall@3':<12}"
    )

    print("-" * 60)

    for name, metrics in [
        ("Semantic", semantic_metrics),
        ("BM25", bm25_metrics),
        ("Hybrid", hybrid_metrics),
    ]:
        print(
            f"{name:<20}"
            f"{metrics['hit_rate']:<15.3f}"
            f"{metrics['mrr']:<12.3f}"
            f"{metrics['recall']:<12.3f}"
        )


if __name__ == "__main__":
    main()

from app.services.rag.retriever import retrieve_policy_chunks_with_scores
from scripts.evaluation_dataset import EVALUATION_CASES


K_VALUES = [1, 3, 5]


def evaluate():
    results_by_question = []

    # Phase 1: Retrieve and store results.
    for case in EVALUATION_CASES:
        retrieved = retrieve_policy_chunks_with_scores(
            query=case["question"],
            k=max(K_VALUES),
        )

        retrieved_results = [
            {
                "chunk_id": document.metadata.get("chunk_id"),
                "document_id": document.metadata.get("document_id"),
                "score": score,
            }
            for document, score in retrieved
        ]

        results_by_question.append({
            "question": case["question"],
            "expected_document": case["expected_document"],
            "relevant_chunks": case["relevant_chunks"],
            "retrieved_results": retrieved_results,
        })

    # Phase 2: Display individual query results.
    print("\n" + "=" * 100)
    print("EVIDENCE-LEVEL RETRIEVAL EVALUATION")
    print("=" * 100)

    for index, result in enumerate(results_by_question, start=1):
        print(f"\nTEST {index}")
        print(f"QUESTION: {result['question']}")
        print(f"EXPECTED DOCUMENT: {result['expected_document']}")
        print("RETRIEVED RESULTS:")

        for rank, item in enumerate(
            result["retrieved_results"],
            start=1,
        ):
            print(
                f"  Rank {rank}: "
                f"{item['chunk_id']} | "
                f"{item['document_id']} | "
                f"Score: {item['score']:.4f}"
            )

        relevant_chunks = result["relevant_chunks"]

        if relevant_chunks is None:
            print("EVIDENCE GROUND TRUTH: NOT VERIFIED")
            continue

        print(f"EXPECTED EVIDENCE: {relevant_chunks}")

        for k in K_VALUES:
            top_results = result["retrieved_results"][:k]

            retrieved_docs = [
                item["document_id"] for item in top_results
            ]

            retrieved_chunks = [
                item["chunk_id"] for item in top_results
            ]

            document_hit = (
                result["expected_document"] in retrieved_docs
            )

            evidence_hit = bool(
                set(relevant_chunks) & set(retrieved_chunks)
            )

            print(
                f"  @ {k}: "
                f"Document Hit={document_hit}, "
                f"Evidence Hit={evidence_hit}"
            )

    # Phase 3: Calculate aggregate metrics.
    print("\n" + "=" * 100)
    print("AGGREGATE METRICS")
    print("=" * 100)

    total_cases = len(results_by_question)

    evidence_cases = [
        result
        for result in results_by_question
        if result["relevant_chunks"] is not None
    ]

    for k in K_VALUES:
        document_hits = 0
        evidence_hits = 0
        reciprocal_rank_sum = 0.0

        for result in results_by_question:
            top_results = result["retrieved_results"][:k]

            retrieved_docs = [
                item["document_id"] for item in top_results
            ]

            if result["expected_document"] in retrieved_docs:
                document_hits += 1

        for result in evidence_cases:
            top_results = result["retrieved_results"][:k]

            relevant_chunks = set(result["relevant_chunks"])

            matching_ranks = [
                rank
                for rank, item in enumerate(
                    top_results,
                    start=1,
                )
                if item["chunk_id"] in relevant_chunks
            ]

            if matching_ranks:
                evidence_hits += 1
                reciprocal_rank_sum += 1 / matching_ranks[0]

        document_hit_rate = document_hits / total_cases

        evidence_hit_rate = (
            evidence_hits / len(evidence_cases)
            if evidence_cases else 0
        )

        evidence_mrr = (
            reciprocal_rank_sum / len(evidence_cases)
            if evidence_cases else 0
        )

        print(f"\nMETRICS @ {k}")
        print(
            f"Document HitRate@{k}: "
            f"{document_hit_rate:.3f} "
            f"({document_hits}/{total_cases})"
        )
        print(
            f"Evidence HitRate@{k}: "
            f"{evidence_hit_rate:.3f} "
            f"({evidence_hits}/{len(evidence_cases)})"
        )
        print(f"Evidence MRR@{k}: {evidence_mrr:.3f}")


if __name__ == "__main__":
    evaluate()


from app.services.rag.retriever import retrieve_policy_chunks_with_scores
from app.services.rag.reranker import rerank_documents
from scripts.evaluation_dataset import EVALUATION_CASES


K_VALUES = [1, 3, 5]


def find_first_rank(results, target_field, target_value):
    """Find the first 1-based rank matching a metadata value."""
    return next(
        (
            rank
            for rank, item in enumerate(results, start=1)
            if item[target_field] == target_value
        ),
        None,
    )


def calculate_mrr(rank, k):
    """Calculate reciprocal rank if the result is within K."""
    if rank is not None and rank <= k:
        return 1 / rank
    return 0.0


def evaluate():
    results_by_question = []

    for case in EVALUATION_CASES:
        question = case["question"]
        expected_document = case["expected_document"]
        relevant_chunks = set(case["relevant_chunks"])

        # Stage 1: Retrieve top 5 candidates using semantic search.
        semantic_results = retrieve_policy_chunks_with_scores(
            query=question,
            k=max(K_VALUES),
        )

        candidate_documents = [
            document for document, score in semantic_results
        ]

        # Stage 2: Rerank the same candidates.
        reranked_results = rerank_documents(
            query=question,
            documents=candidate_documents,
        )

        results_by_question.append({
            "question": question,
            "expected_document": expected_document,
            "relevant_chunks": relevant_chunks,
            "semantic_results": [
                {
                    "chunk_id": document.metadata.get("chunk_id"),
                    "document_id": document.metadata.get("document_id"),
                    "score": score,
                }
                for document, score in semantic_results
            ],
            "reranked_results": [
                {
                    "chunk_id": document.metadata.get("chunk_id"),
                    "document_id": document.metadata.get("document_id"),
                    "score": score,
                }
                for document, score in reranked_results
            ],
        })

    print("\n" + "=" * 100)
    print("SEMANTIC RETRIEVAL VS CROSS-ENCODER RERANKING")
    print("=" * 100)

    for result in results_by_question:
        print(f"\nQUESTION: {result['question']}")
        print("-" * 100)

        for label, key in [
            ("SEMANTIC TOP 5", "semantic_results"),
            ("RERANKED TOP 5", "reranked_results"),
        ]:
            print(f"\n{label}")

            for rank, item in enumerate(result[key], start=1):
                print(
                    f"{rank}. {item['chunk_id']} | "
                    f"{item['document_id']} | "
                    f"Score: {item['score']:.4f}"
                )

    print("\n" + "=" * 100)
    print("AGGREGATE METRICS")
    print("=" * 100)

    total = len(results_by_question)

    for k in K_VALUES:
        semantic_document_hits = 0
        reranked_document_hits = 0

        semantic_evidence_hits = 0
        reranked_evidence_hits = 0

        semantic_evidence_mrr = 0.0
        reranked_evidence_mrr = 0.0

        semantic_authority_mrr = 0.0
        reranked_authority_mrr = 0.0

        for result in results_by_question:
            expected_document = result["expected_document"]
            relevant_chunks = result["relevant_chunks"]

            semantic_results = result["semantic_results"]
            reranked_results = result["reranked_results"]

            semantic_top_k = semantic_results[:k]
            reranked_top_k = reranked_results[:k]

            # Document HitRate
            if any(
                item["document_id"] == expected_document
                for item in semantic_top_k
            ):
                semantic_document_hits += 1

            if any(
                item["document_id"] == expected_document
                for item in reranked_top_k
            ):
                reranked_document_hits += 1

            # Evidence ranking
            semantic_evidence_rank = find_first_rank(
                semantic_results,
                "chunk_id",
                None,
            ) if not relevant_chunks else next(
                (
                    rank
                    for rank, item in enumerate(semantic_results, start=1)
                    if item["chunk_id"] in relevant_chunks
                ),
                None,
            )

            reranked_evidence_rank = next(
                (
                    rank
                    for rank, item in enumerate(reranked_results, start=1)
                    if item["chunk_id"] in relevant_chunks
                ),
                None,
            )

            if (
                semantic_evidence_rank is not None
                and semantic_evidence_rank <= k
            ):
                semantic_evidence_hits += 1

            if (
                reranked_evidence_rank is not None
                and reranked_evidence_rank <= k
            ):
                reranked_evidence_hits += 1

            semantic_evidence_mrr += calculate_mrr(
                semantic_evidence_rank, k
            )
            reranked_evidence_mrr += calculate_mrr(
                reranked_evidence_rank, k
            )

            # Authority ranking: first chunk from expected document.
            semantic_authority_rank = find_first_rank(
                semantic_results,
                "document_id",
                expected_document,
            )

            reranked_authority_rank = find_first_rank(
                reranked_results,
                "document_id",
                expected_document,
            )

            semantic_authority_mrr += calculate_mrr(
                semantic_authority_rank, k
            )
            reranked_authority_mrr += calculate_mrr(
                reranked_authority_rank, k
            )

        print(f"\n@{k}")

        print(
            f"Semantic Document HitRate: "
            f"{semantic_document_hits / total:.3f}"
        )
        print(
            f"Reranked Document HitRate: "
            f"{reranked_document_hits / total:.3f}"
        )

        print(
            f"Semantic Evidence HitRate: "
            f"{semantic_evidence_hits / total:.3f}"
        )
        print(
            f"Reranked Evidence HitRate: "
            f"{reranked_evidence_hits / total:.3f}"
        )

        print(
            f"Semantic Evidence MRR: "
            f"{semantic_evidence_mrr / total:.3f}"
        )
        print(
            f"Reranked Evidence MRR: "
            f"{reranked_evidence_mrr / total:.3f}"
        )

        print(
            f"Semantic Authority MRR: "
            f"{semantic_authority_mrr / total:.3f}"
        )
        print(
            f"Reranked Authority MRR: "
            f"{reranked_authority_mrr / total:.3f}"
        )


if __name__ == "__main__":
    evaluate()

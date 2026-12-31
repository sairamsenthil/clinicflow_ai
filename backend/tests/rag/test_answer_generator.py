from unittest.mock import MagicMock, patch

import pytest
from langchain_core.documents import Document

from app.services.rag import answer_generator


def create_documents():
    return [
        Document(
            page_content="Clinic hours are Monday to Friday, 9 AM to 6 PM.",
            metadata={
                "document_id": "DOC-01",
                "title": "Clinic Operating Hours",
                "page_number": 2,
                "chunk_id": "CHUNK-00001",
            },
        ),
        Document(
            page_content="Refunds are processed within 5 to 7 business days.",
            metadata={
                "document_id": "DOC-04",
                "title": "Refund Policy",
                "page_number": 3,
                "chunk_id": "CHUNK-00002",
            },
        ),
    ]


def test_build_context_formats_document_metadata():
    documents = create_documents()

    context = answer_generator.build_context(documents)

    assert "[Source: DOC-01 | Page: 2 | Title: Clinic Operating Hours]" in context
    assert "[Source: DOC-04 | Page: 3 | Title: Refund Policy]" in context
    assert "Clinic hours are Monday to Friday" in context
    assert "Refunds are processed within 5 to 7 business days." in context
    assert "\n\n---\n\n" in context


def test_build_context_returns_empty_string_for_no_documents():
    assert answer_generator.build_context([]) == ""


def test_extract_citations_returns_document_and_page_pairs():
    answer = (
        "The clinic operates on weekdays. "
        "[Source: DOC-01 | Page: 2] "
        "Refunds take 5 to 7 business days. "
        "[Source: DOC-04 | Page: 3]"
    )

    citations = answer_generator.extract_citations(answer)

    assert citations == {
        ("DOC-01", 2),
        ("DOC-04", 3),
    }


def test_extract_citations_handles_lowercase_document_ids():
    answer = "[Source: doc-01 | Page: 2]"

    assert answer_generator.extract_citations(answer) == {
        ("DOC-01", 2)
    }


def test_extract_citations_ignores_malformed_citations():
    answer = (
        "[Source: DOC-01 | Page: 2] "
        "[Source: INVALID | Page: 3]"
    )

    assert answer_generator.extract_citations(answer) == {
        ("DOC-01", 2)
    }


def test_validate_citations_accepts_valid_citation():
    documents = create_documents()
    answer = "Clinic hours are 9 AM to 6 PM. [Source: DOC-01 | Page: 2]"

    result = answer_generator.validate_citations(answer, documents)

    assert result["is_valid"] is True
    assert result["valid_citations"] == {("DOC-01", 2)}
    assert result["invalid_citations"] == set()
    assert result["malformed_citations"] == []


def test_validate_citations_rejects_unknown_document():
    documents = create_documents()
    answer = "Clinic hours are available. [Source: DOC-09 | Page: 2]"

    result = answer_generator.validate_citations(answer, documents)

    assert result["is_valid"] is False
    assert result["invalid_citations"] == {("DOC-09", 2)}


def test_validate_citations_rejects_unknown_page():
    documents = create_documents()
    answer = "Clinic hours are available. [Source: DOC-01 | Page: 99]"

    result = answer_generator.validate_citations(answer, documents)

    assert result["is_valid"] is False
    assert result["invalid_citations"] == {("DOC-01", 99)}


def test_validate_citations_rejects_malformed_citation():
    documents = create_documents()
    answer = "Clinic hours are available. [Source: DOC-01 | Page: two]"

    result = answer_generator.validate_citations(answer, documents)

    assert result["is_valid"] is False
    assert result["malformed_citations"]


def test_validate_citations_rejects_answer_without_citations():
    documents = create_documents()

    result = answer_generator.validate_citations(
        "Clinic hours are 9 AM to 6 PM.",
        documents,
    )

    assert result["is_valid"] is False
    assert result["valid_citations"] == set()


def test_generate_policy_answer_rejects_empty_question():
    with pytest.raises(ValueError, match="Question cannot be empty"):
        answer_generator.generate_policy_answer("")


def test_generate_policy_answer_returns_insufficient_relevance_response():
    documents = create_documents()
    scored_documents = [(documents[0], 0.2)]

    with (
        patch(
            "app.services.rag.answer_generator.retrieve_policy_chunks_with_scores",
            return_value=scored_documents,
        ),
        patch(
            "app.services.rag.answer_generator.is_retrieval_relevant",
            return_value=False,
        ),
        patch(
            "app.services.rag.answer_generator.record_stage"
        ),
        patch(
            "app.services.rag.answer_generator.record_rag_pipeline"
        ) as pipeline_mock,
    ):
        result = answer_generator.generate_policy_answer("unrelated question")

    assert result["sources"] == []
    assert "couldn't find relevant information" in result["answer"]

    pipeline_data = pipeline_mock.call_args.args[0]
    assert pipeline_data["generation_status"] == "insufficient_relevance"
    assert pipeline_data["counts"]["selected"] == 0


def test_generate_policy_answer_handles_llm_exception():
    documents = create_documents()

    with (
        patch(
            "app.services.rag.answer_generator.retrieve_policy_chunks_with_scores",
            return_value=[(documents[0], 0.9)],
        ),
        patch(
            "app.services.rag.answer_generator.is_retrieval_relevant",
            return_value=True,
        ),
        patch(
            "app.services.rag.answer_generator.create_answer_chain",
            side_effect=RuntimeError("LLM unavailable"),
        ),
        patch(
            "app.services.rag.answer_generator.record_stage"
        ),
    ):
        result = answer_generator.generate_policy_answer("clinic hours")

    assert result["sources"] == []
    assert result["generation_status"] == "failed"
    assert "temporarily unable" in result["answer"]


@pytest.mark.parametrize("empty_answer", ["", "   ", None])
def test_generate_policy_answer_rejects_empty_llm_response(empty_answer):
    documents = create_documents()
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = empty_answer

    with (
        patch(
            "app.services.rag.answer_generator.retrieve_policy_chunks_with_scores",
            return_value=[(documents[0], 0.9)],
        ),
        patch(
            "app.services.rag.answer_generator.is_retrieval_relevant",
            return_value=True,
        ),
        patch(
            "app.services.rag.answer_generator.create_answer_chain",
            return_value=mock_chain,
        ),
        patch(
            "app.services.rag.answer_generator.record_stage"
        ),
    ):
        result = answer_generator.generate_policy_answer("clinic hours")

    assert result["sources"] == []
    assert result["generation_status"] == "empty_response"


def test_generate_policy_answer_rejects_invalid_citations():
    documents = create_documents()
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = (
        "Clinic hours are available. [Source: DOC-09 | Page: 99]"
    )

    with (
        patch(
            "app.services.rag.answer_generator.retrieve_policy_chunks_with_scores",
            return_value=[(documents[0], 0.9)],
        ),
        patch(
            "app.services.rag.answer_generator.is_retrieval_relevant",
            return_value=True,
        ),
        patch(
            "app.services.rag.answer_generator.create_answer_chain",
            return_value=mock_chain,
        ),
        patch(
            "app.services.rag.answer_generator.record_stage"
        ),
    ):
        result = answer_generator.generate_policy_answer("clinic hours")

    assert result["generation_status"] == "citation_validation_failed"
    assert result["sources"] == []
    assert result["citation_validation"]["is_valid"] is False


def test_generate_policy_answer_returns_validated_sources():
    documents = create_documents()
    mock_chain = MagicMock()
    mock_chain.invoke.return_value = (
        "Clinic hours are Monday to Friday, 9 AM to 6 PM. "
        "[Source: DOC-01 | Page: 2]"
    )

    with (
        patch(
            "app.services.rag.answer_generator.retrieve_policy_chunks_with_scores",
            return_value=[(documents[0], 0.9)],
        ),
        patch(
            "app.services.rag.answer_generator.is_retrieval_relevant",
            return_value=True,
        ),
        patch(
            "app.services.rag.answer_generator.create_answer_chain",
            return_value=mock_chain,
        ),
        patch(
            "app.services.rag.answer_generator.record_stage"
        ),
        patch(
            "app.services.rag.answer_generator.record_rag_pipeline"
        ) as pipeline_mock,
    ):
        result = answer_generator.generate_policy_answer("clinic hours")

    assert result["generation_status"] == "success"
    assert result["citation_validation"]["is_valid"] is True
    assert result["sources"] == [
        {
            "document_id": "DOC-01",
            "title": "Clinic Operating Hours",
            "page_number": 2,
        }
    ]

    pipeline_data = pipeline_mock.call_args.args[0]
    assert pipeline_data["generation_status"] == "success"
    assert pipeline_data["counts"]["selected"] == 1

def test_create_answer_chain_uses_configured_llm_and_parser():
    prompt_mock = MagicMock()
    llm_mock = MagicMock()
    parser_mock = MagicMock()
    intermediate_chain = MagicMock()
    expected_chain = MagicMock()

    prompt_mock.__or__.return_value = intermediate_chain
    intermediate_chain.__or__.return_value = expected_chain

    with (
        patch.object(
            answer_generator.ChatPromptTemplate,
            "from_messages",
            return_value=prompt_mock,
        ) as prompt_factory,
        patch.object(
            answer_generator,
            "ChatOllama",
            return_value=llm_mock,
        ) as llm_factory,
        patch.object(
            answer_generator,
            "StrOutputParser",
            return_value=parser_mock,
        ),
    ):
        result = answer_generator.create_answer_chain()

    prompt_factory.assert_called_once()

    llm_factory.assert_called_once_with(
        model=answer_generator.settings.OLLAMA_CHAT_MODEL,
        base_url=answer_generator.settings.OLLAMA_BASE_URL,
        temperature=0.2,
        num_ctx=4096,
    )

    prompt_mock.__or__.assert_called_once_with(llm_mock)
    intermediate_chain.__or__.assert_called_once_with(parser_mock)

    assert result is expected_chain
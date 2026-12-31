import logging

import pymupdf
import pytest

from app.services.rag import pdf_loader


def create_pdf(path, pages):
    pdf = pymupdf.open()

    for page_text in pages:
        page = pdf.new_page()

        if page_text:
            page.insert_text((72, 72), page_text)

    pdf.save(path)
    pdf.close()


def test_missing_policy_directory_raises_file_not_found(tmp_path, monkeypatch):
    missing_directory = tmp_path / "missing"

    monkeypatch.setattr(
        pdf_loader,
        "POLICY_DIRECTORY",
        missing_directory,
    )

    with pytest.raises(FileNotFoundError, match="Policy directory not found"):
        pdf_loader.extract_pdf_documents()


def test_empty_policy_directory_raises_file_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(
        pdf_loader,
        "POLICY_DIRECTORY",
        tmp_path,
    )

    with pytest.raises(FileNotFoundError, match="No PDF files found"):
        pdf_loader.extract_pdf_documents()


def test_valid_pdf_is_extracted_page_by_page(tmp_path, monkeypatch):
    create_pdf(
        tmp_path / "DOC-01_clinic_information.pdf",
        [
            "SmileCare Dental Clinic operating information.",
            "Clinic contact and location information.",
        ],
    )

    monkeypatch.setattr(
        pdf_loader,
        "POLICY_DIRECTORY",
        tmp_path,
    )

    documents = pdf_loader.extract_pdf_documents()

    assert len(documents) == 2
    assert "SmileCare Dental Clinic" in documents[0].page_content
    assert "Clinic contact" in documents[1].page_content
    assert documents[0].metadata["page_number"] == 1
    assert documents[1].metadata["page_number"] == 2


def test_empty_pages_are_skipped(tmp_path, monkeypatch, caplog):
    create_pdf(
        tmp_path / "DOC-01_clinic_information.pdf",
        [
            "Clinic operating information.",
            "",
            "Clinic contact information.",
        ],
    )

    monkeypatch.setattr(
        pdf_loader,
        "POLICY_DIRECTORY",
        tmp_path,
    )

    with caplog.at_level(logging.WARNING):
        documents = pdf_loader.extract_pdf_documents()

    assert len(documents) == 2
    assert [doc.metadata["page_number"] for doc in documents] == [1, 3]
    assert "Empty page" in caplog.text


def test_document_metadata_is_assigned_correctly(tmp_path, monkeypatch):
    create_pdf(
        tmp_path / "DOC-04_refund_policy.pdf",
        ["Refunds are processed after approval."],
    )

    monkeypatch.setattr(
        pdf_loader,
        "POLICY_DIRECTORY",
        tmp_path,
    )

    documents = pdf_loader.extract_pdf_documents()

    assert len(documents) == 1

    metadata = documents[0].metadata

    assert metadata["document_id"] == "DOC-04"
    assert metadata["title"] == "Refund Policy"
    assert metadata["category"] == "Refund Policy"
    assert metadata["version"] == "1.0"
    assert metadata["effective_date"] == "2026-12-18"
    assert metadata["status"] == "active"
    assert metadata["source"] == "DOC-04_refund_policy.pdf"
    assert metadata["page_number"] == 1


def test_pdf_without_document_id_is_skipped(tmp_path, monkeypatch, caplog):
    create_pdf(
        tmp_path / "clinic_information.pdf",
        ["Clinic information."],
    )

    monkeypatch.setattr(
        pdf_loader,
        "POLICY_DIRECTORY",
        tmp_path,
    )

    with caplog.at_level(logging.WARNING):
        documents = pdf_loader.extract_pdf_documents()

    assert documents == []
    assert "Skipping PDF without document ID" in caplog.text


def test_unregistered_document_id_is_skipped(tmp_path, monkeypatch, caplog):
    create_pdf(
        tmp_path / "DOC-99_unknown_policy.pdf",
        ["Unknown policy information."],
    )

    monkeypatch.setattr(
        pdf_loader,
        "POLICY_DIRECTORY",
        tmp_path,
    )

    with caplog.at_level(logging.WARNING):
        documents = pdf_loader.extract_pdf_documents()

    assert documents == []
    assert "No metadata registered for: DOC-99" in caplog.text


def test_corrupted_pdf_does_not_stop_valid_pdf_extraction(
    tmp_path,
    monkeypatch,
    caplog,
):
    (tmp_path / "DOC-02_corrupted.pdf").write_bytes(
        b"This is not a valid PDF file."
    )

    create_pdf(
        tmp_path / "DOC-01_valid.pdf",
        ["Valid clinic policy information."],
    )

    monkeypatch.setattr(
        pdf_loader,
        "POLICY_DIRECTORY",
        tmp_path,
    )

    with caplog.at_level(logging.ERROR):
        documents = pdf_loader.extract_pdf_documents()

    assert len(documents) == 1
    assert documents[0].metadata["document_id"] == "DOC-01"
    assert "Failed to extract PDF" in caplog.text

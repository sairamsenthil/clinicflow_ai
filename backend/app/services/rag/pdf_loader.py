
from pathlib import Path
import logging
import re

import pymupdf
from langchain_core.documents import Document

logger = logging.getLogger(__name__)

POLICY_DIRECTORY = (
    Path(__file__).resolve().parents[3]
    / "storage"
    / "documents"
    / "policies"
)

# Central registry for the 10 clinic policy documents.
DOCUMENT_METADATA = {
    "DOC-01": {
        "title": "Clinic Information",
        "category": "Clinic Information",
    },
    "DOC-02": {
        "title": "Consultation Fees Policy",
        "category": "Consultation Fees",
    },
    "DOC-03": {
        "title": "Appointment Cancellation Policy",
        "category": "Cancellation Policy",
    },
    "DOC-04": {
        "title": "Refund Policy",
        "category": "Refund Policy",
    },
    "DOC-05": {
        "title": "Appointment Booking Policy",
        "category": "Appointment Booking Policy",
    },
    "DOC-06": {
        "title": "Dentist Profiles and Specialisations",
        "category": "Dentist Profiles",
    },
    "DOC-07": {
        "title": "Dental Insurance Information Policy",
        "category": "Insurance Information",
    },
    "DOC-08": {
        "title": "Patient Preparation Instructions",
        "category": "Patient Preparation",
    },
    "DOC-09": {
        "title": "Emergency Escalation Policy",
        "category": "Emergency Escalation",
    },
    "DOC-10": {
        "title": "Frequently Asked Questions",
        "category": "FAQs",
    },
}


def extract_pdf_documents() -> list[Document]:
    """
    Extract policy PDFs page by page.

    Each page becomes a LangChain Document with
    document-level and page-level metadata.
    """

    documents: list[Document] = []

    if not POLICY_DIRECTORY.exists():
        raise FileNotFoundError(
            f"Policy directory not found: {POLICY_DIRECTORY}"
        )

    pdf_files = sorted(POLICY_DIRECTORY.glob("*.pdf"))

    if not pdf_files:
        raise FileNotFoundError(
            f"No PDF files found in: {POLICY_DIRECTORY}"
        )

    for pdf_path in pdf_files:

        match = re.search(r"DOC-\d+", pdf_path.name)

        if not match:
            logger.warning(
                "Skipping PDF without document ID: %s",
                pdf_path.name,
            )
            continue

        document_id = match.group(0)

        if document_id not in DOCUMENT_METADATA:
            logger.warning(
                "No metadata registered for: %s",
                document_id,
            )
            continue

        try:
            with pymupdf.open(pdf_path) as pdf:

                for page_index, page in enumerate(pdf):

                    text = page.get_text("text").strip()

                    if not text:
                        logger.warning(
                            "Empty page: %s, page %s",
                            pdf_path.name,
                            page_index + 1,
                        )
                        continue

                    metadata = {
                        "document_id": document_id,
                        "title": DOCUMENT_METADATA[document_id]["title"],
                        "category": DOCUMENT_METADATA[document_id]["category"],
                        "version": "1.0",
                        "effective_date": "2026-12-18",
                        "status": "active",
                        "source": pdf_path.name,
                        "page_number": page_index + 1,
                    }

                    documents.append(
                        Document(
                            page_content=text,
                            metadata=metadata,
                        )
                    )

        except Exception:
            logger.exception(
                "Failed to extract PDF: %s",
                pdf_path.name,
            )

    return documents

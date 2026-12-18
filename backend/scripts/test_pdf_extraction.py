
import logging
from collections import defaultdict

from app.services.rag.pdf_loader import extract_pdf_documents

logging.basicConfig(level=logging.WARNING)

EXPECTED_DOCUMENTS = {
    f"DOC-{number:02d}" for number in range(1, 11)
}


def main():
    print("\nStarting PDF extraction test...\n")

    documents = extract_pdf_documents()

    if not documents:
        print("ERROR: No text was extracted.")
        return

    grouped_documents = defaultdict(list)

    for document in documents:
        document_id = document.metadata["document_id"]
        grouped_documents[document_id].append(document)

    total_characters = 0

    print("=" * 65)
    print("PDF EXTRACTION REPORT")
    print("=" * 65)

    for document_id in sorted(grouped_documents):

        pages = grouped_documents[document_id]

        character_count = sum(
            len(page.page_content) for page in pages
        )

        total_characters += character_count

        print(f"\nDocument ID : {document_id}")
        print(f"Pages read  : {len(pages)}")
        print(f"Characters  : {character_count:,}")
        print(f"Source file : {pages[0].metadata['source']}")

        print("\nFirst page preview:")
        print(pages[0].page_content[:250])
        print("-" * 65)

    extracted_ids = set(grouped_documents.keys())
    missing_ids = EXPECTED_DOCUMENTS - extracted_ids

    print("\nFINAL SUMMARY")
    print("=" * 65)
    print(f"Documents extracted : {len(extracted_ids)}/10")
    print(f"Pages extracted     : {len(documents)}")
    print(f"Total characters    : {total_characters:,}")

    if missing_ids:
        print(f"Missing documents   : {sorted(missing_ids)}")
    else:
        print("Missing documents   : None")

    if extracted_ids == EXPECTED_DOCUMENTS:
        print("\nSUCCESS: All 10 policy documents were extracted.")
    else:
        print("\nWARNING: Some policy documents need investigation.")


if __name__ == "__main__":
    main()

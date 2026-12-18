
from collections import defaultdict

from app.services.rag.pdf_loader import extract_pdf_documents


def main():
    documents = extract_pdf_documents()

    grouped = defaultdict(list)

    for document in documents:
        grouped[document.metadata["document_id"]].append(document)

    print("\nDOCUMENT METADATA VALIDATION")
    print("=" * 65)

    for document_id in sorted(grouped):

        pages = grouped[document_id]
        metadata = pages[0].metadata

        print(f"\nDocument ID : {document_id}")
        print(f"Title       : {metadata['title']}")
        print(f"Category    : {metadata['category']}")
        print(f"Version     : {metadata['version']}")
        print(f"Effective   : {metadata['effective_date']}")
        print(f"Status      : {metadata['status']}")
        print(f"Source      : {metadata['source']}")
        print(f"Pages       : {len(pages)}")

        assert all(
            page.metadata["document_id"] == document_id
            for page in pages
        )

        assert all(
            page.metadata["page_number"] > 0
            for page in pages
        )

    print("\nMetadata validation completed.")


if __name__ == "__main__":
    main()

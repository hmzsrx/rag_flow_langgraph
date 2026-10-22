

import pymupdf



def extract_text_from_pdf(file_path: str) -> str:
    """Extract readable text from a PDF file."""

    extracted_pages = []

    with pymupdf.open(file_path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            page_text = page.get_text("text")

            if page_text.strip():
                extracted_pages.append(
                    f"Page {page_number}\n{page_text}"
                )

    text = "\n\n".join(extracted_pages)

    if not text.strip():
        raise ValueError(
            "PDF se text nahi mila. Ho sakta hai PDF scanned image ho."
        )

    return text

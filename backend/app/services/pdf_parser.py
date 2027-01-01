import fitz


def parse_pdf(file_path: str) -> str:
    pages = []

    with fitz.open(file_path) as document:
        for page in document:
            pages.append(page.get_text())

    return "\n".join(pages)

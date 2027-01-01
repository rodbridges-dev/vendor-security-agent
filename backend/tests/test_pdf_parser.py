import fitz

from app.services.pdf_parser import parse_pdf


def test_parse_pdf(tmp_path):
    pdf_path = tmp_path / "test.pdf"

    document = fitz.open()

    page = document.new_page()
    page.insert_text((72, 72), "Hello from page one.")

    page = document.new_page()
    page.insert_text((72, 72), "Hello from page two.")

    document.save(pdf_path)
    document.close()

    text = parse_pdf(str(pdf_path))

    assert "Hello from page one." in text
    assert "Hello from page two." in text

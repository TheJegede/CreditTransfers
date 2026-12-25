from pathlib import Path


def classify(file_path: Path) -> str:
    """Return 'pesc_xml', 'born_digital_pdf', or 'scanned_pdf'."""
    suffix = file_path.suffix.lower()
    if suffix in (".xml",):
        return "pesc_xml"

    if suffix not in (".pdf",):
        raise ValueError(f"Unsupported file type: {suffix}")

    try:
        import pdfplumber

        with pdfplumber.open(file_path) as pdf:
            total_chars = 0
            page_count = len(pdf.pages)
            for page in pdf.pages[:5]:  # sample first 5 pages
                text = page.extract_text() or ""
                total_chars += len(text.strip())

        chars_per_page = total_chars / max(page_count, 1)
        return "born_digital_pdf" if chars_per_page > 50 else "scanned_pdf"
    except Exception:
        return "scanned_pdf"

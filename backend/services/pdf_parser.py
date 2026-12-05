import fitz

def extract_text(pdf_path):
    doc = fitz.open(pdf_path)

    pages = []

    for page_num, page in enumerate(doc, start=1):
        pages.append(f"[Page {page_num}]\n{page.get_text()}")

    doc.close()

    return "\n".join(pages)
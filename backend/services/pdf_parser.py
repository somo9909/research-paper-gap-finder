import re
import fitz  # PyMuPDF

SECTION_PATTERNS = [
    ("Abstract", re.compile(r"^\s*(?:\d+\.?\s*)?abstract\b", re.I)),
    ("Introduction", re.compile(r"^\s*(?:[IVX\d]+\.?\s*)?introduction\b", re.I)),
    ("Related Work", re.compile(r"^\s*(?:[IVX\d]+\.?\s*)?(?:related\s+work|literature\s+review|background)\b", re.I)),
    ("Methodology", re.compile(r"^\s*(?:[IVX\d]+\.?\s*)?(?:method(?:s|ology)?|proposed\s+(?:system|approach|model)|architecture|materials\s+and\s+methods)\b", re.I)),
    ("Experiments & Results", re.compile(r"^\s*(?:[IVX\d]+\.?\s*)?(?:experiments?|experimental\s+(?:setup|results)|results?(?:\s+and\s+discussion)?|evaluation|performance)\b", re.I)),
    ("Discussion", re.compile(r"^\s*(?:[IVX\d]+\.?\s*)?discussion\b", re.I)),
    ("Limitations", re.compile(r"^\s*(?:[IVX\d]+\.?\s*)?(?:limitations?|threats\s+to\s+validity|challenges)\b", re.I)),
    ("Conclusion & Future Work", re.compile(r"^\s*(?:[IVX\d]+\.?\s*)?(?:conclusions?(?:\s+and\s+future\s+work)?|future\s+(?:work|directions)|summary)\b", re.I)),
    ("References", re.compile(r"^\s*(?:[IVX\d]+\.?\s*)?(?:references|bibliography)\b", re.I)),
]


def _detect_section(line: str, current_section: str) -> str:
    clean = line.strip()
    if len(clean) > 70 or len(clean) < 4:
        return current_section
    for sec_name, pattern in SECTION_PATTERNS:
        if pattern.match(clean):
            return sec_name
    return current_section


def _split_sentences(text: str) -> list[str]:
    text = re.sub(r"-\s*\n\s*", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    # Protect common academic abbreviations before splitting
    protected = re.sub(
        r"\b(et al|Fig|Tab|Eq|Dr|Mr|Ms|Prof|vs|e\.g|i\.e|Ref|No|Vol)\.",
        lambda m: m.group(1) + "<DOT>",
        text,
        flags=re.I,
    )
    raw = re.split(r"\.(?=\s+[A-Z0-9])", protected)
    sentences = []
    for s in raw:
        s = s.replace("<DOT>", ".").strip()
        if not s.endswith("."):
            s += "."
        if len(s) >= 25:
            sentences.append(s)
    return sentences


def parse_paper_structured(file_path: str) -> dict:
    doc = fitz.open(file_path)
    current_section = "Front Matter"
    records = []
    full_pages = []
    title = ""

    for page_idx, page in enumerate(doc, start=1):
        # Sort blocks top-to-bottom, left-to-right for multi-column academic PDFs
        blocks = sorted(page.get_text("blocks"), key=lambda b: (round(b[1] / 12), b[0]))
        page_lines = []

        for b in blocks:
            if b[6] != 0:  # skip image blocks
                continue
            block_text = b[4].strip()
            if not block_text:
                continue

            if page_idx == 1 and not title and len(block_text.split()) >= 3:
                first_line = block_text.splitlines()[0].strip()
                if not re.match(r"^(ieee|proceedings|vol\.|issn|arxiv)", first_line, re.I):
                    title = first_line

            for line in block_text.splitlines():
                current_section = _detect_section(line, current_section)

            page_lines.append(block_text)

            if current_section == "References":
                continue

            for sent in _split_sentences(block_text):
                records.append({
                    "text": sent,
                    "page": f"p. {page_idx}",
                    "page_num": page_idx,
                    "section": current_section,
                })

        full_pages.append(f"[Page {page_idx}]\n" + "\n".join(page_lines))

    return {
        "title": title or file_path.split("/")[-1].split("\\")[-1],
        "page_count": len(doc),
        "records": records,
        "full_text": "\n\n".join(full_pages),
    }


def extract_text(file_path: str) -> str:
    return parse_paper_structured(file_path)["full_text"]
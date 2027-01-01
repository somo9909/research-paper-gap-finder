import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from services.pdf_parser import parse_paper_structured

CONTRIBUTION_CUES = re.compile(
    r"\b(we propose|this paper presents|this study|our approach|our method|"
    r"we introduce|we develop|aims? to|novel|outperforms?|achieves?|"
    r"accuracy|precision|recall|f1|iou|latency|fps|dataset|framework|architecture)\b",
    re.I,
)

NOISE_PREFIXES = (
    "keywords",
    "index terms",
    "fig.",
    "fig ",
    "figure ",
    "table ",
    "copyright",
    "doi:",
    "http",
    "corresponding author",
    "acknowledg",
)

CITATION_RE = re.compile(r"\s*\[\d+(?:\s*[-,–]\s*\d+)*\]")
WHITESPACE_RE = re.compile(r"\s+")
METRIC_RE = re.compile(r"\b\d+(?:\.\d+)?%|\b\d+(?:\.\d+)?\s*(?:ms|fps|s|db)\b", re.I)


def _clean_sentence(text: str) -> str:
    """Remove inline citations and collapse messy whitespace."""
    text = CITATION_RE.sub("", text)
    text = text.replace("—", " - ").replace("–", " - ")
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text


def _is_readable_sentence(text: str) -> bool:
    """Filter out PDF noise, metadata lines, and giant wall-of-text sentences."""
    if not text or not (45 <= len(text) <= 280):
        return False

    low = text.lower()
    if low.startswith(NOISE_PREFIXES):
        return False
    if "@" in text or "ieee.org" in low or "arxiv:" in low:
        return False

    # Skip lines that are mostly symbols/numbers instead of actual prose
    alpha_chars = sum(c.isalpha() for c in text)
    if alpha_chars / len(text) < 0.65:
        return False

    return True


def _format_page(page_value) -> str:
    """Normalize page badge so it always renders cleanly as '*(p. N)*'."""
    if page_value is None or str(page_value).strip() == "":
        return ""
    page_str = str(page_value).strip()
    if page_str.lower().startswith("p."):
        return f"*({page_str})*"
    return f"*(p. {page_str})*"


def _top_sentences(
    records: list[dict],
    target_sections: set[str] | None,
    used_keys: set[str],
    top_k: int = 2,
) -> list[str]:
    subset = []
    for r in records:
        if target_sections is not None and r.get("section") not in target_sections:
            continue
        cleaned = _clean_sentence(r.get("text", ""))
        if not _is_readable_sentence(cleaned):
            continue
        dedup_key = cleaned.lower()[:90]
        if dedup_key in used_keys:
            continue
        subset.append({**r, "clean": cleaned, "dedup_key": dedup_key})

    if not subset:
        return []

    texts = [r["clean"] for r in subset]
    try:
        vec = TfidfVectorizer(stop_words="english", max_features=500)
        tfidf = vec.fit_transform(texts)
        raw_scores = np.asarray(tfidf.sum(axis=1)).ravel()
    except ValueError:
        raw_scores = np.ones(len(texts))

    # Normalize by sqrt(word_count) so TF-IDF doesn't always pick the longest sentence
    word_counts = np.array([max(len(t.split()), 1) for t in texts], dtype=float)
    scores = raw_scores / np.sqrt(word_counts)

    for idx, r in enumerate(subset):
        text = r["clean"]
        if CONTRIBUTION_CUES.search(text):
            scores[idx] *= 1.35
        if METRIC_RE.search(text):
            scores[idx] *= 1.30
        if len(text) > 220:
            scores[idx] *= 0.80  # gentle preference for crisper, easier-to-read lines

    ranked_indices = np.argsort(scores)[::-1][:top_k]
    selected = [subset[i] for i in sorted(ranked_indices)]

    output = []
    for r in selected:
        used_keys.add(r["dedup_key"])
        page_badge = _format_page(r.get("page"))
        output.append(f"{r['clean']} {page_badge}".strip())
    return output


def summarize_paper(file_path: str) -> str:
    parsed = parse_paper_structured(file_path)
    records = parsed.get("records", [])

    if not records:
        return "No extractable text found in this PDF (it may be a scanned image PDF)."

    used_keys: set[str] = set()

    overview = _top_sentences(
        records, {"Abstract", "Introduction", "Front Matter"}, used_keys, top_k=2
    )
    methods = _top_sentences(records, {"Methodology"}, used_keys, top_k=2)
    results = _top_sentences(
        records, {"Experiments & Results", "Discussion"}, used_keys, top_k=2
    )
    conclusions = _top_sentences(
        records, {"Conclusion & Future Work", "Limitations"}, used_keys, top_k=2
    )

    # Fallback if section headers weren't standard
    if not (overview or methods or results):
        general = _top_sentences(records, None, used_keys, top_k=5)
        if not general:
            return "Could not extract clear summary sentences from this PDF."
        return "### Key Highlights\n" + "\n".join(f"- {s}" for s in general)

    sections = []
    if overview:
        sections.append("### Problem & Objective\n" + "\n".join(f"- {s}" for s in overview))
    if methods:
        sections.append("### Methodology\n" + "\n".join(f"- {s}" for s in methods))
    if results:
        sections.append("### Key Findings & Metrics\n" + "\n".join(f"- {s}" for s in results))
    if conclusions:
        sections.append("### Conclusions & Scope\n" + "\n".join(f"- {s}" for s in conclusions))

    return "\n\n".join(sections)


def summarize(text_or_path: str) -> str:
    if text_or_path.lower().endswith(".pdf"):
        return summarize_paper(text_or_path)
    return text_or_path[:1500]

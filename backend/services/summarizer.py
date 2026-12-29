import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from services.pdf_parser import parse_paper_structured

CONTRIBUTION_CUES = re.compile(
    r"\b(we propose|this paper presents|our approach|novel|outperforms|achieves|accuracy|f1|iou|latency|fps|dataset|framework|architecture)\b",
    re.I,
)


def _top_sentences(records: list[dict], target_sections: set[str] | None, top_k: int = 3) -> list[str]:
    subset = [
        r for r in records
        if (target_sections is None or r["section"] in target_sections)
        and 40 <= len(r["text"]) <= 420
    ]
    if not subset:
        return []

    texts = [r["text"] for r in subset]
    try:
        vec = TfidfVectorizer(stop_words="english", max_features=500)
        tfidf = vec.fit_transform(texts)
        scores = np.asarray(tfidf.sum(axis=1)).ravel()
    except ValueError:
        scores = np.ones(len(texts))

    for idx, r in enumerate(subset):
        if CONTRIBUTION_CUES.search(r["text"]):
            scores[idx] *= 1.35
        if re.search(r"\b\d+(?:\.\d+)?%", r["text"]):
            scores[idx] *= 1.25

    ranked_indices = np.argsort(scores)[::-1][:top_k]
    # Keep original reading order
    selected = [subset[i] for i in sorted(ranked_indices)]
    return [f"{r['text']} *({r['page']})*" for r in selected]


def summarize_paper(file_path: str) -> str:
    parsed = parse_paper_structured(file_path)
    records = parsed["records"]

    if not records:
        return "No extractable text found in this PDF (it may be a scanned image PDF)."

    overview = _top_sentences(records, {"Abstract", "Introduction", "Front Matter"}, top_k=2)
    methods = _top_sentences(records, {"Methodology"}, top_k=2)
    results = _top_sentences(records, {"Experiments & Results", "Discussion"}, top_k=2)
    conclusions = _top_sentences(records, {"Conclusion & Future Work", "Limitations"}, top_k=2)

    # Fallback if section headers weren't standard
    if not (overview or methods or results):
        general = _top_sentences(records, None, top_k=5)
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
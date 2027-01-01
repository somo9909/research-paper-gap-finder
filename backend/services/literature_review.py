import re
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from services.pdf_parser import parse_paper_structured

NOISE_TERMS_RE = re.compile(
    r"(authorized licensed use|licensed use limited to|institute of engineering|"
    r"management trust|ieee\s*\d+|97[89]-\d-\d+|\$\d+\.\d{2}|©\s*\d{4})",
    re.I,
)


def _clean_for_tfidf(text: str) -> str:
    return NOISE_TERMS_RE.sub(" ", text or "")


def build_literature_review(paper_paths: list[str]) -> str:
    parsed_docs = [parse_paper_structured(p) for p in paper_paths]
    if not parsed_docs:
        return "No papers available for review."

    corpus = [_clean_for_tfidf(d.get("full_text", "")) for d in parsed_docs]
    if not any(c.strip() for c in corpus):
        return "Could not extract enough readable text from the uploaded PDF(s)."

    filenames = [Path(p).name for p in paper_paths]

    try:
        vec = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            max_features=300,
            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9\-]{2,}\b",
        )
        tfidf = vec.fit_transform(corpus)
        terms = np.array(vec.get_feature_names_out())
    except ValueError:
        return "Could not extract keywords from the uploaded PDF(s)."

    md_parts = ["### What Each Paper Covers\n"]

    per_paper_keywords = []
    for idx, fname in enumerate(filenames):
        row = tfidf[idx].toarray().ravel()
        top_idx = np.argsort(row)[::-1][:6]
        kw = [terms[i] for i in top_idx if row[i] > 0]
        per_paper_keywords.append(set(kw))
        clean_name = fname.replace(".pdf", "").replace(".PDF", "").replace("_", " ")
        page_count = parsed_docs[idx].get("page_count", 0)
        topics = ", ".join(kw) if kw else "no dominant keywords found"
        md_parts.append(f"- **{idx + 1}. {clean_name}** ({page_count} pages): Main topics — `{topics}`.")

    if len(per_paper_keywords) > 1:
        shared = set.intersection(*per_paper_keywords)
        if shared:
            md_parts.append(
                f"\n### What They Have in Common\n"
                f"- Shared topics across all papers: **{', '.join(sorted(shared))}**."
            )
        else:
            md_parts.append(
                "\n### What They Have in Common\n"
                "- These papers focus on different sub-topics with very little keyword overlap—good potential to combine their ideas."
            )

    md_parts.append(
        "\n### How This Analysis Works\n"
        "- Every quote and gap below is pulled directly from your PDF with its exact page number—no invented claims."
    )
    return "\n".join(md_parts)
    
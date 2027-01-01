import re
from pathlib import Path
from services.pdf_parser import parse_paper_structured

CITATION_RE = re.compile(r"\s*\[\d+(?:\s*[-,–]\s*\d+)*\]")
WHITESPACE_RE = re.compile(r"\s+")

# Blocks IEEE/ACM/Elsevier copyright footers, licenses, and metadata lines
WATERMARK_RE = re.compile(
    r"(authorized licensed use|licensed use limited to|ieee\s*\d+|97[89]-\d-\d+|"
    r"\$\d+\.\d{2}|©\s*\d{4}|all rights reserved|creative commons|arxiv:|"
    r"doi:\s*10\.|proceedings of|corresponding author|institute of engineering|"
    r"management trust|download(?:ed)? on|restrictions apply|ieee xplore)",
    re.I,
)

GAP_RULES = [
    {
        "category": "Dataset & Real-World Testing",
        "severity": "High",
        "pattern": re.compile(
            r"\b(small dataset|lack of diverse|single dataset|synthetic data|"
            r"only evaluated on|only tested on|generaliz(?:e|ation)|"
            r"unseen environments|adverse weather|low[- ]light|varying light|"
            r"unstructured data|real[- ]world)\b",
            re.I,
        ),
        "title": "Needs testing on more real-world data",
        "direction": "Test the system on a larger, more varied dataset (different lighting, weather, cameras, or environments) to confirm it works reliably outside the lab.",
    },
    {
        "category": "Speed & Hardware Limits",
        "severity": "High",
        "pattern": re.compile(
            r"\b(computational (?:cost|overhead|complexity)|high latency|"
            r"memory footprint|real[- ]time constraint|scalability|bottleneck|"
            r"resource[- ]constrained|edge device|slow inference|high cost)\b",
            re.I,
        ),
        "title": "May be too slow or heavy for real-time use",
        "direction": "Make the model smaller and faster (for example, quantization or a lighter model) and measure its real-world speed on low-cost hardware.",
    },
    {
        "category": "Known Weaknesses",
        "severity": "High",
        "pattern": re.compile(
            r"\b(limitation(?:s)?|drawback(?:s)?|shortcoming(?:s)?|weakness(?:es)?|"
            r"fail(?:s|ed)? to|unable to|struggle(?:s|d)? (?:with|to)|"
            r"degrade(?:s|d)? when|cannot handle|not integrated)\b",
            re.I,
        ),
        "title": "Authors noted a clear limitation or failure case",
        "direction": "Build a focused fix or backup mechanism for the exact failure case mentioned here, and compare before-and-after results.",
    },
    {
        "category": "Future Work",
        "severity": "Medium",
        "pattern": re.compile(
            r"\b(future work|remains to be|yet to be explored|open (?:problem|challenge|question)|"
            r"further investigation|warrants further|left for future|plan to extend|"
            r"promising direction|can be improved)\b",
            re.I,
        ),
        "title": "Open idea left for future research",
        "direction": "Pick up the follow-up idea suggested by the authors, implement it, and benchmark it against the paper's original results.",
    },
    {
        "category": "Missing Comparisons",
        "severity": "Low",
        "pattern": re.compile(
            r"\b(not (?:measured|evaluated|tested|considered)|absence of|"
            r"without considering|ignores|neglects|human evaluation|ablation study)\b",
            re.I,
        ),
        "title": "Some metrics or comparisons are missing",
        "direction": "Run a side-by-side comparison measuring each component separately so it's clear what actually drives performance.",
    },
]


def _clean_quote(text: str) -> str:
    text = CITATION_RE.sub("", text or "")
    text = text.replace("—", " - ").replace("–", " - ")
    return WHITESPACE_RE.sub(" ", text).strip()


def _is_valid_gap_sentence(sent: str) -> bool:
    if not (45 <= len(sent) <= 280):
        return False
    if WATERMARK_RE.search(sent):
        return False
    low = sent.lower()
    if low.startswith(("keywords", "index terms", "fig.", "figure ", "table ", "copyright")):
        return False
    # Skip sentences that are mostly digits/symbols
    alpha_ratio = sum(c.isalpha() for c in sent) / len(sent)
    if alpha_ratio < 0.65:
        return False
    return True


def find_gaps_for_papers(
    paper_paths: list[str],
    max_per_paper: int = 4,
    max_total: int = 12,
) -> list[dict]:
    all_gaps = []
    seen_quotes = set()

    for path in paper_paths:
        parsed = parse_paper_structured(path)
        filename = Path(path).name
        paper_gaps = []
        used_categories = set()

        for rec in parsed.get("records", []):
            sent = _clean_quote(rec.get("text", ""))
            if not _is_valid_gap_sentence(sent):
                continue

            for rule in GAP_RULES:
                if not rule["pattern"].search(sent):
                    continue

                norm = sent.lower()[:85]
                if norm in seen_quotes:
                    break
                seen_quotes.add(norm)

                severity = rule["severity"]
                if rec.get("section") in {"Limitations", "Conclusion & Future Work"} and severity == "Medium":
                    severity = "High"

                # Prefer 1 card per category first to avoid repetitive cards
                priority = 0 if rule["category"] not in used_categories else 1
                used_categories.add(rule["category"])

                paper_gaps.append({
                    "_priority": priority,
                    "title": rule["title"],
                    "category": rule["category"],
                    "severity": severity,
                    "verified": True,
                    "verification_note": f"Found directly in the '{rec.get('section', 'Body')}' section.",
                    "evidence": {
                        "paper": filename,
                        "page": rec.get("page"),
                        "quote": sent,
                    },
                    "proposed_direction": rule["direction"],
                })
                break

        severity_rank = {"High": 0, "Medium": 1, "Low": 2}
        paper_gaps.sort(key=lambda g: (g["_priority"], severity_rank.get(g["severity"], 1)))
        for g in paper_gaps[:max_per_paper]:
            g.pop("_priority", None)
            all_gaps.append(g)

    severity_rank = {"High": 0, "Medium": 1, "Low": 2}
    all_gaps.sort(key=lambda g: severity_rank.get(g["severity"], 1))
    return all_gaps[:max_total]

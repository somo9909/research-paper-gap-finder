import re
from services.pdf_parser import parse_paper_structured

GAP_RULES = [
    {
        "category": "Dataset & Generalization Gap",
        "severity": "High",
        "pattern": re.compile(
            r"\b(limited to|restricted to|small dataset|lack of diverse|single dataset|synthetic data|only evaluated on|generaliz(?:e|ation)|unseen environments|adverse weather|low[- ]light)\b",
            re.I,
        ),
        "title_template": "Limited dataset diversity and real-world generalization",
        "direction": "Expand evaluation across multi-domain, real-world benchmarks under varied environmental conditions (lighting, weather, and edge cases) to validate cross-domain robustness.",
    },
    {
        "category": "Performance & Scalability Bottleneck",
        "severity": "High",
        "pattern": re.compile(
            r"\b(computational (?:cost|overhead|complexity)|high latency|memory footprint|real[- ]time constraint|scalability|bottleneck|resource[- ]constrained|edge device|slow inference)\b",
            re.I,
        ),
        "title_template": "Computational overhead and real-time deployment constraints",
        "direction": "Apply model compression (INT8/FP16 quantization, structured pruning, or knowledge distillation) and profile end-to-end latency on target edge hardware.",
    },
    {
        "category": "Explicit Author-Stated Limitation",
        "severity": "High",
        "pattern": re.compile(
            r"\b(limitation(?:s)?|drawback(?:s)?|shortcoming(?:s)?|weakness(?:es)?|fail(?:s|ed)? to|unable to|struggle(?:s|d)? (?:with|to)|degrade(?:s|d)? when|cannot handle)\b",
            re.I,
        ),
        "title_template": "Unresolved failure modes and methodological limitations",
        "direction": "Design targeted ablation studies addressing the identified failure cases and introduce hybrid fallback or adaptive error-handling mechanisms.",
    },
    {
        "category": "Open Future Work",
        "severity": "Medium",
        "pattern": re.compile(
            r"\b(future work|remains to be|yet to be explored|open (?:problem|challenge|question)|further investigation|warrants further|left for future|plan to extend|promising direction)\b",
            re.I,
        ),
        "title_template": "Explicitly identified open direction for future research",
        "direction": "Implement and benchmark the author-proposed extension against current state-of-the-art baselines to close this open problem.",
    },
    {
        "category": "Evaluation & Metric Gap",
        "severity": "Low",
        "pattern": re.compile(
            r"\b(not (?:measured|evaluated|tested|considered)|absence of|without considering|ignores|neglects|human evaluation|ablation study)\b",
            re.I,
        ),
        "title_template": "Missing ablation or end-to-end evaluation metrics",
        "direction": "Conduct systematic component-wise ablation studies and incorporate standardized end-to-end evaluation metrics alongside baseline comparisons.",
    },
]


def find_gaps_for_papers(paper_paths: list[str]) -> list[dict]:
    gaps = []
    seen_quotes = set()

    for path in paper_paths:
        parsed = parse_paper_structured(path)
        filename = path.split("/")[-1].split("\\")[-1]

        for rec in parsed["records"]:
            sent = rec["text"]
            if len(sent) < 35 or len(sent) > 380:
                continue

            for rule in GAP_RULES:
                if rule["pattern"].search(sent):
                    norm = sent.lower()[:80]
                    if norm in seen_quotes:
                        continue
                    seen_quotes.add(norm)

                    # Boost severity if found directly inside Limitations or Conclusion sections
                    severity = rule["severity"]
                    if rec["section"] in {"Limitations", "Conclusion & Future Work"} and severity == "Medium":
                        severity = "High"

                    gaps.append({
                        "title": rule["title_template"],
                        "category": rule["category"],
                        "severity": severity,
                        "verified": True,
                        "verification_note": f"Exact verbatim match extracted from '{rec['section']}' section.",
                        "evidence": {
                            "paper": filename,
                            "page": rec["page"],
                            "quote": sent,
                        },
                        "proposed_direction": rule["direction"],
                    })
                    break  # One primary gap classification per sentence

    # Sort High severity first, cap at top 12 cleanest gaps
    severity_rank = {"High": 0, "Medium": 1, "Low": 2}
    gaps.sort(key=lambda g: severity_rank.get(g["severity"], 1))
    return gaps[:12]
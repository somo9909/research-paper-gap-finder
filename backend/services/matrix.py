import re
from pathlib import Path
from services.pdf_parser import parse_paper_structured

DATASET_RE = re.compile(
    r"\b(?:dataset|corpus|benchmark|trained on|evaluated on|tested on|validated on|"
    r"using the|collected from)\b[^.]{0,120}",
    re.I,
)

METHOD_RE = re.compile(
    r"\b(?:proposed|we use|we employ|we apply|we adopt|architecture|model|"
    r"algorithm|framework|network|classifier|transformer|regression|neural|yolo|bert|resnet|svm|random forest)\b[^.]{0,120}",
    re.I,
)

# Captures common quantitative metrics across domains (%, F1, AUC, mAP, FPS, latency, RMSE, p-value, etc.)
METRIC_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?\s*%|\d+(?:\.\d+)?\s*(?:ms|fps|gb|mb|ghz|mhz|epochs?)|"
    r"(?:accuracy|precision|recall|f1[- ]?score|auc|roc|map(?:@0\.5(?::0\.95)?)?|iou|rmse|mae|loss|latency|throughput|p\s*[<=>]\s*0\.\d+)"
    r"\s*(?:of|:|=|is|was)?\s*\d+(?:\.\d+)?\s*%?)",
    re.I,
)

HARDWARE_RE = re.compile(
    r"\b(?:nvidia|rtx\s*\d+|gtx\s*\d+|tesla\s*[a-z0-9]+|a100|v100|t4|"
    r"esp32|esp8266|arduino|stm32|microcontroller|"
    r"raspberry\s*pi\s*\d?[a-z]?|jetson(?:\s*nano|\s*xavier|\s*orin)?|"
    r"intel\s*core\s*i\d|amd\s*ryzen|gpu|cpu|tpu|cuda|ram|vram|gb\s*ram|edge\s*device)\b",
    re.I,
)

LIMITATION_RE = re.compile(
    r"\b(?:limitation|drawback|shortcoming|weakness|fail(?:s|ed)? to|unable to|"
    r"struggle(?:s|d)? (?:with|to)|cannot handle|future work|remains to be|limited to|"
    r"constrained by|high cost|small dataset|lack of)\b",
    re.I,
)

WATERMARK_RE = re.compile(
    r"(authorized licensed use|licensed use limited to|ieee\s*\d+|97[89]-\d-\d+|"
    r"\$\d+\.\d{2}|©\s*\d{4}|all rights reserved|creative commons|doi:\s*10\.|"
    r"management trust|institute of engineering|restrictions apply)",
    re.I,
)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _dedupe_cap(items: list[str], cap: int = 5) -> list[str]:
    seen = set()
    out = []
    for item in items:
        norm = item.lower()[:60]
        if norm not in seen:
            seen.add(norm)
            out.append(item)
        if len(out) >= cap:
            break
    return out


def extract_paper_matrix(pdf_path: str) -> dict:
    parsed = parse_paper_structured(pdf_path)
    filename = Path(pdf_path).name

    datasets, methods, metrics, hardware, limitations = [], [], [], [], []

    for rec in parsed.get("records", []):
        sent = _clean(rec.get("text", ""))
        if not (25 <= len(sent) <= 320) or WATERMARK_RE.search(sent):
            continue

        page = str(rec.get("page") or "").replace("p.", "").strip()

        if DATASET_RE.search(sent):
            datasets.append(f"{sent} (p. {page})" if page else sent)

        if METHOD_RE.search(sent):
            methods.append(f"{sent} (p. {page})" if page else sent)

        for m in METRIC_RE.findall(sent):
            metrics.append(m.strip())

        for h in HARDWARE_RE.findall(sent):
            hardware.append(h.strip())

        if LIMITATION_RE.search(sent):
            limitations.append({
                "quote": sent,
                "page": page,
                "section": rec.get("section", "Body"),
            })

    # Deduplicate limitations by quote prefix
    unique_limits = []
    seen_lim = set()
    for lim in limitations:
        norm = lim["quote"].lower()[:70]
        if norm not in seen_lim:
            seen_lim.add(norm)
            unique_limits.append(lim)
        if len(unique_limits) >= 6:
            break

    return {
        "filename": filename,
        "page_count": parsed.get("page_count", 0),
        "datasets": _dedupe_cap(datasets, 4),
        "methods": _dedupe_cap(methods, 4),
        "metrics": _dedupe_cap(metrics, 8),
        "hardware": _dedupe_cap(hardware, 6),
        "limitations": unique_limits,
    }

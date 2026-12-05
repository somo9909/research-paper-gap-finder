import json
import re
import time
import unicodedata
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    InternalServerError,
    NotFoundError,
    RateLimitError,
)
from services.config import GROQ_API_KEY

client = Groq(api_key=GROQ_API_KEY)
MODEL_NAME = "openai/gpt-oss-120b"

_PLACEHOLDERS = {"", "not stated in paper", "n/a", "none", "unknown"}
_CURLY_QUOTES = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u201a": "'",
    "\u2032": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u201e": '"',
    "\u2033": '"',
})


def _normalize(text: str) -> str:
    """Normalize text: NFKC, rejoin hyphenated breaks, straighten quotes, strip markers, collapse whitespace."""
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", text)
    s = s.replace("\u00ad", "")
    s = re.sub(r"(\w)-\s*\r?\n\s*(\w)", r"\1\2", s)
    s = s.translate(_CURLY_QUOTES)
    s = re.sub(r"===\s*Paper:\s*[^=\n]+===", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\[(?:Paper:\s*[^|\]]+\|\s*)?Page\s+\d+\]", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def _inject_paper_page_markers(text: str) -> str:
    """Convert '=== Paper: name ===' + '[Page N]' blocks into '[Paper: name | Page N]' markers."""
    if not text:
        return ""
    current_paper = None
    out_lines = []
    paper_header_re = re.compile(r"^===\s*Paper:\s*(.+?)\s*===\s*$", re.IGNORECASE)
    page_only_re = re.compile(r"^\[Page\s+(\d+)\]\s*$", re.IGNORECASE)

    for line in text.splitlines():
        header_match = paper_header_re.match(line.strip())
        if header_match:
            current_paper = header_match.group(1).strip()
            continue
        page_match = page_only_re.match(line.strip())
        if page_match and current_paper:
            out_lines.append(f"[Paper: {current_paper} | Page {page_match.group(1)}]")
        else:
            out_lines.append(line)

    return "\n".join(out_lines)


def _clip_source_text(text: str, max_chars: int = 24000) -> str:
    """Clip source text across papers fairly, keeping head and tail of each paper."""
    if len(text) <= max_chars:
        return text

    chunks = re.split(r"(?=\[Paper:\s*[^|\]]+\|\s*Page\s+1\b)", text)
    chunks = [c for c in chunks if c.strip()]
    if len(chunks) <= 1:
        head = int(max_chars * 0.65)
        tail = max_chars - head
        return f"{text[:head]}\n\n...[middle truncated]...\n\n{text[-tail:]}"

    budget = max(2000, max_chars // len(chunks))
    clipped_chunks = []
    for chunk in chunks:
        if len(chunk) <= budget:
            clipped_chunks.append(chunk)
        else:
            head = int(budget * 0.65)
            tail = budget - head
            clipped_chunks.append(f"{chunk[:head]}\n...[middle truncated]...\n{chunk[-tail:]}")
    return "\n\n".join(clipped_chunks)


def _parse_pages(marked_text: str) -> list[dict]:
    """Split source text into per-page entries using [Page N] / [Paper: ... | Page N] markers."""
    marker_re = re.compile(r"\[(?:Paper:\s*([^|\]]+?)\s*\|\s*)?Page\s+(\d+)\]", re.IGNORECASE)
    matches = list(marker_re.finditer(marked_text))
    if not matches:
        return [{"paper": None, "page": None, "norm": _normalize(marked_text)}]

    pages = []
    for idx, match in enumerate(matches):
        paper = match.group(1).strip() if match.group(1) else None
        page_num = int(match.group(2))
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(marked_text)
        raw_chunk = marked_text[match.end():end]
        pages.append({
            "paper": paper,
            "page": page_num,
            "norm": _normalize(raw_chunk),
        })
    return pages


def _match_quote_on_page(
    pages: list[dict],
    cited_paper: str,
    cited_page: str,
    quote: str,
) -> tuple[bool, str]:
    """Verify quote appears (normalized) on the cited page or an adjacent page."""
    norm_quote = _normalize(quote)
    if norm_quote in _PLACEHOLDERS:
        return False, "No exact quote stated in paper"

    has_page_markers = any(p["page"] is not None for p in pages)
    if not has_page_markers:
        found = any(norm_quote in p["norm"] for p in pages)
        return (found, "Quote found in text" if found else "Quote not found in text")

    page_match = re.search(r"\d+", cited_page or "")
    if not page_match:
        return False, "No valid page number cited"
    cited_num = int(page_match.group(0))

    distinct_papers = {p["paper"].lower() for p in pages if p["paper"]}
    cited_paper_norm = (cited_paper or "").strip().lower()
    paper_filter_required = len(distinct_papers) > 1 or (
        cited_paper_norm not in _PLACEHOLDERS and len(distinct_papers) == 1
    )

    def _paper_matches(page_paper: str | None) -> bool:
        if not paper_filter_required or not page_paper:
            return True
        if cited_paper_norm in _PLACEHOLDERS:
            return False
        p_low = page_paper.lower()
        return cited_paper_norm == p_low or cited_paper_norm in p_low or p_low in cited_paper_norm

    candidate_pages = [
        p for p in pages
        if _paper_matches(p["paper"]) and p["page"] in {cited_num - 1, cited_num, cited_num + 1}
    ]

    for p in candidate_pages:
        if norm_quote in p["norm"]:
            if p["page"] == cited_num:
                return True, f"Quote matched on Page {p['page']}"
            return True, f"Quote matched on adjacent Page {p['page']} (cited Page {cited_num})"

    # Check adjacent page boundaries within the same paper (handles quotes split across page breaks)
    for i in range(len(pages) - 1):
        p1, p2 = pages[i], pages[i + 1]
        if (
            p1["paper"] == p2["paper"]
            and _paper_matches(p1["paper"])
            and p2["page"] == p1["page"] + 1
            and cited_num in {p1["page"], p2["page"]}
        ):
            combined_norm = f"{p1['norm']} {p2['norm']}".strip()
            if norm_quote in combined_norm:
                return True, f"Quote matched across Pages {p1['page']}-{p2['page']}"

    return False, f"Quote not found on cited Page {cited_num} or adjacent pages"


def _call_groq_json(prompt: str, temperature: float = 0.2, max_retries: int = 3) -> dict:
    """Call Groq chat completions expecting JSON, with exponential backoff on transient failures."""
    last_error = None
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                temperature=temperature,
            )
            content = response.choices[0].message.content or "{}"
            return json.loads(content)
        except AuthenticationError as exc:
            raise RuntimeError("Groq API authentication failed. Verify GROQ_API_KEY in backend/.env.") from exc
        except NotFoundError as exc:
            raise RuntimeError(f"Groq model '{MODEL_NAME}' is unavailable.") from exc
        except (RateLimitError, APIConnectionError, APITimeoutError, InternalServerError) as exc:
            last_error = exc
        except APIStatusError as exc:
            status = getattr(exc, "status_code", 0) or 0
            if status in {429, 500, 502, 503, 504}:
                last_error = exc
            else:
                raise RuntimeError(f"Groq API error (HTTP {status}): {exc.message}") from exc
        except json.JSONDecodeError as exc:
            last_error = exc

        if attempt < max_retries - 1:
            time.sleep(0.75 * (2 ** attempt))

    if isinstance(last_error, RateLimitError):
        raise RuntimeError(f"Groq rate limit exceeded after {max_retries} attempts. Please retry shortly.") from last_error
    if isinstance(last_error, (APIConnectionError, APITimeoutError)):
        raise RuntimeError(f"Unable to reach Groq API after {max_retries} attempts.") from last_error
    if isinstance(last_error, json.JSONDecodeError):
        raise RuntimeError(f"Groq returned invalid JSON after {max_retries} attempts.") from last_error
    raise RuntimeError(f"Groq request failed after {max_retries} attempts: {last_error}") from last_error


def _semantic_check_gaps(gaps: list[dict]) -> dict[int, dict]:
    """Send ONLY title, why_it_is_a_gap, and quote to verify semantic support."""
    if not gaps:
        return {}

    items = [
        {
            "index": idx,
            "title": g.get("title", ""),
            "why_it_is_a_gap": g.get("why_it_is_a_gap", ""),
            "quote": (g.get("evidence") or {}).get("quote", "not stated in paper"),
        }
        for idx, g in enumerate(gaps)
    ]

    prompt = f"""
You are a strict semantic auditor. For each item below, judge ONLY whether the provided quote supports the gap title and explanation.
Do not assume external facts or paper details not present in the quote.

Verdict values:
- "supported": the quote directly backs the claimed gap and explanation.
- "partial": the quote is somewhat related, but the claim overreaches or adds unsupported details.
- "unsupported": the quote does not support the claim or is "not stated in paper".

Return ONLY valid JSON:
{{
  "checks": [
    {{
      "index": 0,
      "verdict": "supported",
      "reason": "One-line explanation."
    }}
  ]
}}

Items:
{json.dumps(items, ensure_ascii=False)}
"""

    parsed = _call_groq_json(prompt, temperature=0.0)
    results: dict[int, dict] = {}
    for entry in parsed.get("checks", []):
        if isinstance(entry, dict) and "index" in entry:
            verdict = str(entry.get("verdict", "unsupported")).strip().lower()
            if verdict not in {"supported", "partial", "unsupported"}:
                verdict = "unsupported"
            results[int(entry["index"])] = {
                "verdict": verdict,
                "reason": str(entry.get("reason", "")).strip(),
            }
    return results


def _count_papers(marked_text: str) -> int:
    """Count distinct papers from [Paper: ... | Page N] markers (defaults to 1)."""
    papers = {
        m.group(1).strip().lower()
        for m in re.finditer(r"\[Paper:\s*([^|\]]+?)\s*\|\s*Page\s+\d+\]", marked_text, re.IGNORECASE)
    }
    return max(1, len(papers))


def _normalize_severity(value: str) -> str:
    val = (value or "").strip().lower()
    if val in {"high", "critical"}:
        return "High"
    if val in {"low", "minor"}:
        return "Low"
    return "Medium"


def find_research_gaps(summaries, extracted_texts=None):
    raw_source = extracted_texts if extracted_texts else summaries
    marked_source = _inject_paper_page_markers(raw_source)
    clipped_source = _clip_source_text(marked_source, max_chars=24000)
    pages = _parse_pages(marked_source)
    paper_count = _count_papers(marked_source)

    scope_rule = (
        "Only 1 paper is provided: analyze this single paper deeply and NEVER claim to synthesize or compare multiple papers or 'peers'."
        if paper_count == 1
        else f"{paper_count} papers are provided: ground each gap in specific paper(s) and cite the exact paper filename."
    )

    prompt = f"""
Analyze the provided research paper text and summaries.

Rules:
1. Generate 4 to 6 high-impact, non-overlapping research gaps. Do NOT pad with generic or repetitive items.
2. {scope_rule}
3. ONLY use facts explicitly stated in the provided text. NEVER invent classes, numbers, metrics, datasets, hardware, or standards. If a detail is missing, write "not stated in paper".
4. Every gap MUST cite an exact limitation, architecture bottleneck, or missing evaluation from the uploaded paper(s) and include:
   - "title": short, specific gap title
   - "severity": "High", "Medium", or "Low"
   - "evidence": {{
       "paper": paper filename from [Paper: ... | Page N] (or "not stated in paper"),
       "page": page marker e.g. "Page 3" (or "not stated in paper"),
       "quote": exact verbatim quote under 20 words from that page (or "not stated in paper")
     }}
   - "why_it_is_a_gap": concise explanation of the limitation, bottleneck, or missing evaluation
   - "proposed_direction": concrete, actionable next step addressing this specific gap

Return ONLY valid JSON:
{{
  "gaps": [
    {{
      "title": "Short specific gap title",
      "severity": "High",
      "evidence": {{
        "paper": "paper.pdf",
        "page": "Page 1",
        "quote": "exact quote under 20 words from text"
      }},
      "why_it_is_a_gap": "Exact limitation or missing evaluation stated in the paper.",
      "proposed_direction": "Concrete direction to address this gap."
    }}
  ]
}}

Paper Summaries:
{summaries}

Extracted Paper Text (with [Paper: ... | Page N] markers):
{clipped_source}
"""

    data = _call_groq_json(prompt, temperature=0.2)

    raw_gaps = data.get("gaps", [])
    if not isinstance(raw_gaps, list):
        raw_gaps = []
    raw_gaps = [g for g in raw_gaps if isinstance(g, dict)][:6]

    semantic_results = _semantic_check_gaps(raw_gaps)

    results = []
    for idx, gap in enumerate(raw_gaps):
        evidence = gap.get("evidence") or {}
        if isinstance(evidence, str):
            paper, page, quote = "not stated in paper", "not stated in paper", evidence.strip()
        else:
            paper = str(evidence.get("paper") or "not stated in paper").strip()
            page = str(evidence.get("page") or "not stated in paper").strip()
            quote = str(evidence.get("quote") or "not stated in paper").strip()

        quote_matched, page_note = _match_quote_on_page(pages, paper, page, quote)
        sem = semantic_results.get(idx, {"verdict": "unsupported", "reason": "No semantic check returned."})
        verdict = sem["verdict"]
        sem_reason = sem["reason"]

        is_verified = bool(quote_matched and verdict == "supported")
        if not quote_matched:
            note = f"{page_note} (semantic: {verdict})"
        else:
            note = f"{page_note}; {verdict}: {sem_reason}" if sem_reason else f"{page_note}; verdict: {verdict}"

        results.append({
            "title": str(gap.get("title") or "Untitled Gap").strip(),
            "severity": _normalize_severity(str(gap.get("severity") or "Medium")),
            "evidence": {
                "paper": paper,
                "page": page,
                "quote": quote,
            },
            "proposed_direction": str(gap.get("proposed_direction") or "").strip(),
            "verified": is_verified,
            "verification_note": note,
        })

    return results
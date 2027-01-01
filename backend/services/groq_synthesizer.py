import json
import logging
import os
import urllib.request
import urllib.error

logger = logging.getLogger("uvicorn.error")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def _call_groq(prompt: str, max_tokens: int = 2000) -> str | None:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        logger.info("GROQ_API_KEY not set — falling back to deterministic output.")
        return None

    payload = {
        "model": DEFAULT_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a clear, rigorous research assistant. Write in plain English "
                    "that a college student can read effortlessly. Never invent quotes, "
                    "metrics, or page numbers—only use facts present in the provided data."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }

    # Add reasoning_effort="low" for reasoning models so hidden thinking tokens
    # don't eat into max_tokens and truncate the final output.
    if "gpt-oss" in DEFAULT_MODEL:
        payload["reasoning_effort"] = "low"

    req = urllib.request.Request(
        GROQ_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "ResearchPaperGapFinder/1.0",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as exc:
        logger.warning("Groq HTTP error %s: %s", exc.code, exc.reason)
        return None
    except Exception as exc:
        logger.warning("Groq call failed: %s", exc)
        return None


def synthesize_review_with_groq(matrices: list[dict], fallback_review: str) -> str:
    if not matrices:
        return fallback_review

    compact = [
        {
            "paper": m.get("filename"),
            "pages": m.get("page_count"),
            "methods": m.get("methods", [])[:3],
            "datasets": m.get("datasets", [])[:3],
            "metrics": m.get("metrics", [])[:6],
            "hardware": m.get("hardware", [])[:4],
        }
        for m in matrices
    ]

    prompt = (
        "Using ONLY the extracted paper matrix below, write a short, easy-to-read "
        "markdown literature review with these exact headings:\n"
        "### What Each Paper Covers\n"
        "### What They Have in Common\n"
        "### How This Analysis Works\n\n"
        "Keep every bullet crisp (1-2 sentences max). Do not invent facts.\n\n"
        f"Paper Matrix:\n{json.dumps(compact, ensure_ascii=False)}"
    )

    result = _call_groq(prompt, max_tokens=2000)
    return result or fallback_review


def synthesize_gaps_with_groq(
    matrices: list[dict],
    candidate_gaps: list[dict],
    fallback_gaps: list[dict],
) -> list[dict]:
    if not matrices and not candidate_gaps:
        return fallback_gaps

    compact_matrices = [
        {
            "paper": m.get("filename"),
            "methods": m.get("methods", [])[:3],
            "datasets": m.get("datasets", [])[:2],
            "metrics": m.get("metrics", [])[:5],
            "hardware": m.get("hardware", [])[:4],
            "limitations": m.get("limitations", [])[:4],
        }
        for m in matrices
    ]

    prompt = (
        "You are identifying GENUINE open research opportunities from published papers.\n"
        "STRICT RULES:\n"
        "1. NEVER flag sentences where the authors praise their own system (e.g., 'cost-effective', 'scalable', 'superior detection').\n"
        "2. NEVER flag background sentences describing flaws of OLDER/PRIOR studies as a gap in the current paper.\n"
        "3. Prefer fewer, high-signal gaps (2 to 5 total) over filler. Only include real unresolved limits, untested real-world conditions, missing baselines, or explicit future work.\n"
        "4. Assign realistic severity across High, Medium, and Low (do NOT mark everything High).\n\n"
        "Return ONLY valid JSON — a list of objects with this exact schema:\n"
        '[{"title": "...", "category": "...", "severity": "High|Medium|Low", '
        '"paper": "exact filename", "page": "page number or empty", '
        '"quote": "exact supporting quote from input or short summary of missing evidence", '
        '"proposed_direction": "concrete next step in 1-2 plain English sentences"}]\n\n'
        f"Paper Matrices:\n{json.dumps(compact_matrices, ensure_ascii=False)}\n\n"
        f"Verified Candidate Gaps:\n{json.dumps(candidate_gaps[:8], ensure_ascii=False)}"
    )

    raw = _call_groq(prompt, max_tokens=3000)
    if not raw:
        return fallback_gaps

    # Strip ```json ... ``` fences if the model wraps the JSON
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()

    try:
        parsed = json.loads(cleaned)
        if not isinstance(parsed, list) or not parsed:
            return fallback_gaps

        formatted = []
        for g in parsed[:6]:
            if not isinstance(g, dict) or not g.get("title"):
                continue
            sev = g.get("severity", "Medium")
            if sev not in {"High", "Medium", "Low"}:
                sev = "Medium"
            formatted.append({
                "title": str(g["title"]),
                "category": str(g.get("category", "Research Opportunity")),
                "severity": sev,
                "verified": bool(g.get("quote")),
                "verification_note": "Synthesized from your extracted paper matrix & citations.",
                "evidence": {
                    "paper": str(g.get("paper", "")),
                    "page": str(g.get("page", "")),
                    "quote": str(g.get("quote", "")),
                },
                "proposed_direction": str(g.get("proposed_direction", "")),
            })
        return formatted or fallback_gaps
    except Exception as exc:
        logger.warning("Failed to parse Groq JSON gaps: %s", exc)
        return fallback_gaps

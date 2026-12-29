from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, UploadFile, File, HTTPException, Header, Depends
from fastapi.responses import JSONResponse
from pathlib import Path
from services.summarizer import summarize_paper
from services.gap_finder import find_gaps_for_papers
from services.literature_review import build_literature_review
import logging
import uuid

logger = logging.getLogger("uvicorn.error")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_FOLDER = Path("uploads").resolve()
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)


def get_session_dir(
    x_session_id: str | None = Header(default=None, alias="X-Session-ID"),
) -> Path:
    if not x_session_id:
        raise HTTPException(status_code=400, detail="Missing X-Session-ID header")
    try:
        parsed_uuid = uuid.UUID(x_session_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid X-Session-ID header (UUID required)")

    if str(parsed_uuid) != x_session_id.strip().lower():
        raise HTTPException(status_code=400, detail="Invalid X-Session-ID format")

    session_dir = (UPLOAD_FOLDER / str(parsed_uuid)).resolve()
    if not session_dir.is_relative_to(UPLOAD_FOLDER):
        raise HTTPException(status_code=400, detail="Invalid session path")

    session_dir.mkdir(parents=True, exist_ok=True)
    return session_dir


def safe_session_file(session_dir: Path, filename: str) -> Path:
    safe_name = Path(filename).name
    if not safe_name or safe_name in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid filename")
    file_path = (session_dir / safe_name).resolve()
    if not file_path.is_relative_to(session_dir):
        raise HTTPException(status_code=400, detail="Invalid file path")
    return file_path


@app.get("/")
def home():
    return {
        "message": "Research Gap Finder API Running"
    }


@app.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    session_dir: Path = Depends(get_session_dir),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return JSONResponse(
            status_code=400,
            content={"detail": "Only PDF files are allowed"}
        )

    file_path = safe_session_file(session_dir, file.filename)

    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await file.read())

        summary = summarize_paper(str(file_path))

        return {
            "message": "File uploaded successfully",
            "filename": file_path.name,
            "summary": summary
        }
    except Exception as exc:
        logger.exception("Unexpected error while processing upload '%s'", file_path.name)
        return JSONResponse(
            status_code=500,
            content={"detail": f"Failed to process PDF: {exc}"}
        )


@app.post("/analyze-all")
async def analyze_all(session_dir: Path = Depends(get_session_dir)):
    pdf_files = [
        file_path
        for file_path in sorted(session_dir.iterdir())
        if file_path.is_file() and file_path.name.lower().endswith(".pdf")
    ]

    if not pdf_files:
        return JSONResponse(
            status_code=400,
            content={"error": "No PDF files found in uploads folder"}
        )

    pdf_paths = [str(p) for p in pdf_files]
    summaries = [
        {
            "filename": p.name,
            "summary": summarize_paper(str(p))
        }
        for p in pdf_files
    ]

    try:
        literature_review = build_literature_review(pdf_paths)
    except Exception as exc:
        logger.exception("Error generating literature review")
        literature_review = f"Error generating literature review: {exc}"

    try:
        research_gaps = find_gaps_for_papers(pdf_paths)
    except Exception as exc:
        logger.exception("Error generating research gaps")
        research_gaps = f"Error generating research gaps: {exc}"

    return {
        "paper_count": len(summaries),
        "papers": summaries,
        "literature_review": literature_review,
        "research_gaps": research_gaps
    }


@app.delete("/delete/{filename}")
async def delete_paper(
    filename: str,
    session_dir: Path = Depends(get_session_dir),
):
    file_path = safe_session_file(session_dir, filename)
    if file_path.is_file():
        file_path.unlink()
        return {"message": f"{file_path.name} deleted"}
    raise HTTPException(status_code=404, detail="File not found")
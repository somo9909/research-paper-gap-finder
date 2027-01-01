import logging
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

load_dotenv(Path(__file__).resolve().parent / ".env")

from services.database import (
    create_folder,
    delete_history_item,
    delete_paper_record,
    get_conn,
    get_history_item,
    get_latest_analysis,
    init_db,
    init_history_tables,
    list_folders,
    list_history,
    list_papers,
    save_analysis,
    save_analysis_to_folder,
    save_paper,
    save_to_history,
)
from services.gap_finder import find_gaps_for_papers
from services.groq_synthesizer import (
    synthesize_gaps_with_groq,
    synthesize_review_with_groq,
)
from services.literature_review import build_literature_review
from services.matrix import extract_paper_matrix
from services.summarizer import summarize_paper

logger = logging.getLogger("uvicorn.error")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = (BASE_DIR / "uploads").resolve()
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

init_db()
with get_conn() as _conn:
    init_history_tables(_conn)


class FolderCreate(BaseModel):
    name: str


class FolderSaveItem(BaseModel):
    folder_id: int
    title: str
    summary: str = ""
    analysis: dict


def get_session_dir(
    x_session_id: str | None = Header(default=None, alias="X-Session-ID"),
) -> Path:
    if not x_session_id:
        raise HTTPException(status_code=400, detail="Missing X-Session-ID header")
    try:
        parsed_uuid = uuid.UUID(x_session_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid X-Session-ID header (UUID required)",
        )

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
    return {"message": "Research Gap Finder API Running"}


@app.get("/papers")
def get_my_papers(session_dir: Path = Depends(get_session_dir)):
    return {"papers": list_papers(session_dir.name)}


@app.get("/analysis/latest")
def get_my_latest_analysis(session_dir: Path = Depends(get_session_dir)):
    return {"analysis": get_latest_analysis(session_dir.name)}


@app.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    session_dir: Path = Depends(get_session_dir),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return JSONResponse(
            status_code=400,
            content={"detail": "Only PDF files are allowed"},
        )

    file_path = safe_session_file(session_dir, file.filename)

    try:
        with open(file_path, "wb") as buffer:
            buffer.write(await file.read())

        summary = summarize_paper(str(file_path))
        matrix = extract_paper_matrix(str(file_path))
        save_paper(session_dir.name, file_path.name, str(file_path), summary, matrix)

        with get_conn() as conn:
            save_to_history(conn, session_dir.name, file_path.name, summary=summary)

        return {
            "message": "File uploaded successfully",
            "filename": file_path.name,
            "summary": summary,
            "matrix": matrix,
        }
    except Exception as exc:
        logger.exception("Unexpected error while processing upload '%s'", file_path.name)
        return JSONResponse(
            status_code=500,
            content={"detail": f"Failed to process PDF: {exc}"},
        )


@app.post("/analyze-all")
def analyze_all(
    mode: str = Query("all", pattern="^(all|each)$"),
    session_dir: Path = Depends(get_session_dir),
):
    pdf_files = sorted(
        [p for p in session_dir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"],
        key=lambda p: p.name.lower(),
    )
    if not pdf_files:
        return JSONResponse(
            status_code=400,
            content={"error": "No PDF files found in uploads folder"},
        )

    pdf_paths = [str(p) for p in pdf_files]

    if mode == "each":
        per_paper = []
        with get_conn() as conn:
            for idx, p in enumerate(pdf_files, start=1):
                path_str = str(p)
                try:
                    summary = summarize_paper(path_str)
                except Exception as exc:
                    logger.exception("Error summarizing %s", p.name)
                    summary = f"Error summarizing: {exc}"

                matrix = extract_paper_matrix(path_str)

                try:
                    base_review = build_literature_review([path_str])
                except Exception as exc:
                    logger.exception("Error generating review for %s", p.name)
                    base_review = f"Error generating literature review: {exc}"

                try:
                    base_gaps = find_gaps_for_papers([path_str], max_per_paper=6, max_total=6)
                except Exception as exc:
                    logger.exception("Error finding gaps for %s", p.name)
                    base_gaps = []

                review = synthesize_review_with_groq([matrix], base_review)
                gaps = synthesize_gaps_with_groq([matrix], base_gaps, base_gaps)

                paper_entry = {
                    "index": idx,
                    "filename": p.name,
                    "literature_review": review,
                    "research_gaps": gaps,
                }
                per_paper.append(paper_entry)

                save_to_history(
                    conn,
                    session_dir.name,
                    p.name,
                    summary=summary,
                    analysis={
                        "mode": "each",
                        "paper_count": 1,
                        "literature_review": review,
                        "research_gaps": gaps,
                    },
                )

        result = {
            "mode": "each",
            "paper_count": len(pdf_files),
            "per_paper": per_paper,
            "research_gaps": [g for item in per_paper for g in item["research_gaps"]],
            "literature_review": "",
        }
        save_analysis(session_dir.name, mode, len(pdf_files), result)
        return result

    # Default: mode == "all" (combined analysis)
    papers = []
    matrices = []
    for p in pdf_files:
        path_str = str(p)
        try:
            summary = summarize_paper(path_str)
        except Exception as exc:
            logger.exception("Error summarizing %s", p.name)
            summary = f"Error summarizing: {exc}"
        papers.append({"filename": p.name, "summary": summary})
        matrices.append(extract_paper_matrix(path_str))

    try:
        base_review = build_literature_review(pdf_paths)
    except Exception as exc:
        logger.exception("Error generating literature review")
        base_review = f"Error generating literature review: {exc}"

    try:
        base_gaps = find_gaps_for_papers(pdf_paths)
    except Exception as exc:
        logger.exception("Error finding research gaps")
        base_gaps = []

    literature_review = synthesize_review_with_groq(matrices, base_review)
    research_gaps = synthesize_gaps_with_groq(matrices, base_gaps, base_gaps)

    result = {
        "mode": "all",
        "paper_count": len(pdf_files),
        "papers": papers,
        "literature_review": literature_review,
        "research_gaps": research_gaps,
    }
    save_analysis(session_dir.name, mode, len(pdf_files), result)

    with get_conn() as conn:
        for paper in papers:
            save_to_history(
                conn,
                session_dir.name,
                paper["filename"],
                summary=paper["summary"],
                analysis=result,
            )

    return result


@app.delete("/delete/{filename}")
def delete_file(
    filename: str,
    session_dir: Path = Depends(get_session_dir),
):
    file_path = safe_session_file(session_dir, filename)
    deleted_db = delete_paper_record(session_dir.name, file_path.name)

    if file_path.exists():
        file_path.unlink()
    elif not deleted_db:
        raise HTTPException(status_code=404, detail="File not found")

    return {"message": f"{file_path.name} deleted"}


@app.get("/history")
def api_list_history(session_dir: Path = Depends(get_session_dir)):
    with get_conn() as conn:
        return {"history": list_history(conn, session_dir.name)}


@app.get("/history/{item_id}")
def api_get_history(item_id: int, session_dir: Path = Depends(get_session_dir)):
    with get_conn() as conn:
        item = get_history_item(conn, session_dir.name, item_id)
        if not item:
            raise HTTPException(status_code=404, detail="History item not found")
        return {"item": item}


@app.delete("/history/{item_id}")
def api_delete_history(item_id: int, session_dir: Path = Depends(get_session_dir)):
    with get_conn() as conn:
        deleted = delete_history_item(conn, session_dir.name, item_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="History item not found")
        return {"message": "History item deleted"}


@app.get("/folders")
def api_list_folders(session_dir: Path = Depends(get_session_dir)):
    with get_conn() as conn:
        return {"folders": list_folders(conn, session_dir.name)}


@app.post("/folders")
def api_create_folder(
    body: FolderCreate,
    session_dir: Path = Depends(get_session_dir),
):
    if not body.name.strip():
        raise HTTPException(status_code=400, detail="Folder name is required")
    with get_conn() as conn:
        return {"folder": create_folder(conn, session_dir.name, body.name)}


@app.post("/folders/save")
def api_save_to_folder(
    body: FolderSaveItem,
    session_dir: Path = Depends(get_session_dir),
):
    with get_conn() as conn:
        return {
            "saved": save_analysis_to_folder(
                conn,
                body.folder_id,
                body.title,
                body.summary,
                body.analysis,
            )
        }

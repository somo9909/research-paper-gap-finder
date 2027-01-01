import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "research_gap_finder.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_history_tables(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            summary TEXT,
            analysis_json TEXT,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS folders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS folder_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            folder_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            summary TEXT,
            analysis_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (folder_id) REFERENCES folders(id) ON DELETE CASCADE
        )
    """)
    conn.commit()


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                file_path TEXT,
                summary TEXT,
                matrix_json TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(session_id, filename)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                mode TEXT NOT NULL,
                paper_count INTEGER NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        init_history_tables(conn)
        conn.commit()


def save_paper(
    session_id: str,
    filename: str,
    file_path: str,
    summary: str,
    matrix: dict | None = None,
):
    now = datetime.now(timezone.utc).isoformat()
    matrix_str = json.dumps(matrix) if matrix is not None else None
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO papers (session_id, filename, file_path, summary, matrix_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id, filename) DO UPDATE SET
                file_path = excluded.file_path,
                summary = excluded.summary,
                matrix_json = excluded.matrix_json,
                created_at = excluded.created_at
            """,
            (session_id, filename, file_path, summary, matrix_str, now),
        )
        conn.commit()


def list_papers(session_id: str) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT filename, file_path, summary, matrix_json, created_at
            FROM papers
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        ).fetchall()
    return [
        {
            "filename": r["filename"],
            "file_path": r["file_path"],
            "summary": r["summary"] or "",
            "matrix": json.loads(r["matrix_json"]) if r["matrix_json"] else None,
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def delete_paper_record(session_id: str, filename: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM papers WHERE session_id = ? AND filename = ?",
            (session_id, filename),
        )
        # Clear cached active analysis so Upload, Summaries & Analysis stay in sync
        conn.execute(
            "DELETE FROM analyses WHERE session_id = ?",
            (session_id,),
        )
        conn.commit()
        return cur.rowcount > 0


def save_analysis(session_id: str, mode: str, paper_count: int, result: dict):
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO analyses (session_id, mode, paper_count, result_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, mode, paper_count, json.dumps(result), now),
        )
        conn.commit()


def get_latest_analysis(session_id: str) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT result_json
            FROM analyses
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (session_id,),
        ).fetchone()
    if not row or not row["result_json"]:
        return None
    return json.loads(row["result_json"])


def save_to_history(
    conn: sqlite3.Connection,
    session_id: str,
    filename: str,
    summary: str = "",
    analysis: dict | None = None,
):
    now = datetime.now(timezone.utc).isoformat()
    analysis_str = json.dumps(analysis) if analysis is not None else None

    conn.execute(
        "DELETE FROM history WHERE session_id = ? AND filename = ?",
        (session_id, filename),
    )
    conn.execute(
        """
        INSERT INTO history (session_id, filename, summary, analysis_json, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (session_id, filename, summary, analysis_str, now),
    )

    # FIFO cap: keep only the latest 10 items per session
    conn.execute(
        """
        DELETE FROM history
        WHERE session_id = ?
          AND id NOT IN (
              SELECT id FROM history
              WHERE session_id = ?
              ORDER BY id DESC
              LIMIT 10
          )
        """,
        (session_id, session_id),
    )
    conn.commit()


def list_history(conn: sqlite3.Connection, session_id: str) -> list[dict]:
    rows = conn.execute(
        """
        SELECT id, filename, summary, analysis_json, created_at
        FROM history
        WHERE session_id = ?
        ORDER BY id DESC
        LIMIT 10
        """,
        (session_id,),
    ).fetchall()
    return [
        {
            "id": r[0],
            "filename": r[1],
            "summary": r[2] or "",
            "analysis": json.loads(r[3]) if r[3] else None,
            "created_at": r[4],
        }
        for r in rows
    ]


def get_history_item(conn: sqlite3.Connection, session_id: str, item_id: int) -> dict | None:
    r = conn.execute(
        """
        SELECT id, filename, summary, analysis_json, created_at
        FROM history
        WHERE session_id = ? AND id = ?
        """,
        (session_id, item_id),
    ).fetchone()
    if not r:
        return None
    return {
        "id": r[0],
        "filename": r[1],
        "summary": r[2] or "",
        "analysis": json.loads(r[3]) if r[3] else None,
        "created_at": r[4],
    }


def create_folder(conn: sqlite3.Connection, session_id: str, name: str) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        "INSERT INTO folders (session_id, name, created_at) VALUES (?, ?, ?)",
        (session_id, name.strip(), now),
    )
    conn.commit()
    return {"id": cur.lastrowid, "name": name.strip(), "created_at": now, "items": []}


def list_folders(conn: sqlite3.Connection, session_id: str) -> list[dict]:
    folders = conn.execute(
        "SELECT id, name, created_at FROM folders WHERE session_id = ? ORDER BY id DESC",
        (session_id,),
    ).fetchall()
    result = []
    for fid, name, created_at in folders:
        items = conn.execute(
            """
            SELECT id, title, summary, analysis_json, created_at
            FROM folder_items
            WHERE folder_id = ?
            ORDER BY id DESC
            """,
            (fid,),
        ).fetchall()
        result.append({
            "id": fid,
            "name": name,
            "created_at": created_at,
            "items": [
                {
                    "id": i[0],
                    "title": i[1],
                    "summary": i[2] or "",
                    "analysis": json.loads(i[3]) if i[3] else None,
                    "created_at": i[4],
                }
                for i in items
            ],
        })
    return result


def save_analysis_to_folder(
    conn: sqlite3.Connection,
    folder_id: int,
    title: str,
    summary: str,
    analysis: dict,
) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        """
        INSERT INTO folder_items (folder_id, title, summary, analysis_json, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (folder_id, title.strip(), summary or "", json.dumps(analysis), now),
    )
    conn.commit()
    return {
        "id": cur.lastrowid,
        "folder_id": folder_id,
        "title": title.strip(),
        "created_at": now,
    }
def delete_history_item(conn: sqlite3.Connection, session_id: str, item_id: int) -> bool:
    cur = conn.execute(
        "DELETE FROM history WHERE session_id = ? AND id = ?",
        (session_id, item_id),
    )
    conn.commit()
    return cur.rowcount > 0

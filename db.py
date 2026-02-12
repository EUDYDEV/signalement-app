import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "complaints.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                is_anonymous INTEGER NOT NULL DEFAULT 0,
                full_name TEXT,
                service_role TEXT,
                contact TEXT,
                nature TEXT NOT NULL,
                date_lieu TEXT,
                persons TEXT,
                description TEXT NOT NULL,
                status TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attachments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE
            );
            """
        )
        conn.commit()


def complaint_code_exists(code: str) -> bool:
    with get_connection() as conn:
        row = conn.execute("SELECT 1 FROM complaints WHERE code = ?", (code,)).fetchone()
        return row is not None


def insert_complaint(
    code,
    created_at,
    is_anonymous,
    full_name,
    service_role,
    contact,
    nature,
    date_lieu,
    persons,
    description,
    status,
):
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO complaints (
                code, created_at, is_anonymous, full_name, service_role, contact,
                nature, date_lieu, persons, description, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code,
                created_at,
                is_anonymous,
                full_name,
                service_role,
                contact,
                nature,
                date_lieu,
                persons,
                description,
                status,
            ),
        )
        conn.commit()
        return cur.lastrowid


def insert_attachment(complaint_id, filename, stored_path, uploaded_at):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO attachments (complaint_id, filename, stored_path, uploaded_at)
            VALUES (?, ?, ?, ?)
            """,
            (complaint_id, filename, stored_path, uploaded_at),
        )
        conn.commit()


def get_complaint_by_code(code: str):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, code, created_at, nature, status
            FROM complaints
            WHERE code = ?
            """,
            (code,),
        ).fetchone()


def list_complaints():
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, code, created_at, is_anonymous, full_name, service_role, contact, nature, status
            FROM complaints
            ORDER BY id DESC
            """
        ).fetchall()


def get_complaint_by_id(complaint_id: int):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT *
            FROM complaints
            WHERE id = ?
            """,
            (complaint_id,),
        ).fetchone()


def get_attachments_for_complaint(complaint_id: int):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, complaint_id, filename, stored_path, uploaded_at
            FROM attachments
            WHERE complaint_id = ?
            ORDER BY id DESC
            """,
            (complaint_id,),
        ).fetchall()


def get_attachment_by_id(attachment_id: int):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT id, complaint_id, filename, stored_path, uploaded_at
            FROM attachments
            WHERE id = ?
            """,
            (attachment_id,),
        ).fetchone()


def update_complaint_status(complaint_id: int, status: str) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE complaints SET status = ? WHERE id = ?",
            (status, complaint_id),
        )
        conn.commit()
        return cur.rowcount > 0

import os

import psycopg2
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "notesdb")
DB_USER = os.getenv("DB_USER", "notesuser")
DB_PASSWORD = os.getenv("DB_PASSWORD")


def get_connection():
    return psycopg2.connect(
        host=DB_HOST,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
    )


class NoteIn(BaseModel):
    content: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/notes")
def create_note(note: NoteIn):
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO notes (content) VALUES (%s) RETURNING id, content, created_at",
                    (note.content,),
                )
                row = cur.fetchone()
    finally:
        conn.close()
    return {"id": row[0], "content": row[1], "created_at": str(row[2])}


@app.get("/notes")
def list_notes():
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, content, created_at FROM notes ORDER BY id")
                rows = cur.fetchall()
    finally:
        conn.close()
    return [
        {"id": r[0], "content": r[1], "created_at": str(r[2])} for r in rows
    ]

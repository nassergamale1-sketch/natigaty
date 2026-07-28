"""Run the results site locally without Docker.

Usage:
  .venv\\Scripts\\python backend\\scripts\\local_server.py --rebuild
  .venv\\Scripts\\python backend\\scripts\\local_server.py
"""
from __future__ import annotations

import argparse
import os
import re
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILE = ROOT / "data" / "results.xlsx"
DATABASE_FILE = ROOT / "data" / "results.sqlite3"
TOTAL_MAX_DEGREE = 320.0
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def clean(value: object) -> str:
    return "" if value is None else re.sub(r"\s+", " ", str(value).strip())


def normalize_name(value: str) -> str:
    value = clean(value).lower()
    value = re.sub(r"[أإآٱ]", "ا", value)
    return value.replace("ى", "ي")


def to_number(value: object) -> float | None:
    try:
        return float(clean(value).translate(ARABIC_DIGITS).replace("٬", "").replace(",", "").replace("٫", "."))
    except ValueError:
        return None


def import_results(force: bool = False) -> None:
    if DATABASE_FILE.exists() and not force:
        return
    if not SOURCE_FILE.exists():
        raise FileNotFoundError(f"Results file not found: {SOURCE_FILE}")
    if DATABASE_FILE.exists():
        DATABASE_FILE.unlink()

    connection = sqlite3.connect(DATABASE_FILE)
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA synchronous=OFF")
    connection.execute("""CREATE TABLE students (
        seating_no TEXT PRIMARY KEY,
        arabic_name TEXT NOT NULL,
        normalized_name TEXT NOT NULL,
        total_degree REAL,
        percentage REAL,
        general_rank INTEGER,
        student_case_desc TEXT NOT NULL
    )""")
    workbook = load_workbook(SOURCE_FILE, read_only=True, data_only=True)
    sheet = workbook.active
    rows = sheet.iter_rows(values_only=True)
    headers = [clean(value) for value in next(rows)]
    positions = {name: index for index, name in enumerate(headers)}
    required = {"seating_no", "arabic_name", "total_degree", "student_case_desc"}
    if not required.issubset(positions):
        raise ValueError(f"Missing required columns: {', '.join(sorted(required - positions.keys()))}")

    batch: list[tuple[object, ...]] = []
    statement = "INSERT OR REPLACE INTO students VALUES (?, ?, ?, ?, ?, NULL, ?)"
    for row in rows:
        seat = clean(row[positions["seating_no"]]).translate(ARABIC_DIGITS)
        name = clean(row[positions["arabic_name"]])
        degree = to_number(row[positions["total_degree"]])
        case = clean(row[positions["student_case_desc"]]) or "غير محدد"
        if not seat or not name:
            continue
        percentage = round(degree / TOTAL_MAX_DEGREE * 100, 2) if degree is not None else None
        batch.append((seat, name, normalize_name(name), degree, percentage, case))
        if len(batch) == 10_000:
            connection.executemany(statement, batch)
            connection.commit()
            batch.clear()
    if batch:
        connection.executemany(statement, batch)
    connection.execute("CREATE INDEX students_normalized_name_idx ON students(normalized_name)")
    connection.execute("""WITH ranked AS (
        SELECT seating_no, DENSE_RANK() OVER (ORDER BY total_degree DESC) AS rank
        FROM students
        WHERE student_case_desc LIKE '%ناجح%' AND total_degree IS NOT NULL
    )
    UPDATE students SET general_rank = (SELECT rank FROM ranked WHERE ranked.seating_no = students.seating_no)
    WHERE seating_no IN (SELECT seating_no FROM ranked)""")
    connection.commit()
    connection.close()
    workbook.close()


def row_to_result(row: sqlite3.Row) -> dict:
    return {**dict(row), "total_max_degree": TOTAL_MAX_DEGREE, "is_successful": "ناجح" in row["student_case_desc"]}


@asynccontextmanager
async def lifespan(app: FastAPI):
    import_results()
    yield


app = FastAPI(default_response_class=ORJSONResponse, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):[0-9]+",
    allow_methods=["GET"],
    allow_headers=["*"],
)


def query_one(statement: str, values: tuple[object, ...]) -> sqlite3.Row | None:
    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row
    row = connection.execute(statement, values).fetchone()
    connection.close()
    return row


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/results/{seating_no}")
def result_by_seat(seating_no: str) -> dict:
    seat = seating_no.translate(ARABIC_DIGITS)
    if not re.fullmatch(r"[0-9]{4,16}", seat):
        raise HTTPException(422, "رقم الجلوس غير صحيح")
    row = query_one("SELECT * FROM students WHERE seating_no = ?", (seat,))
    if row is None:
        raise HTTPException(404, "لم يتم العثور على النتيجة")
    return row_to_result(row)


@app.get("/api/search")
def search_by_name(name: str = Query(min_length=3, max_length=100), limit: int = Query(10, ge=1, le=20)) -> list[dict]:
    connection = sqlite3.connect(DATABASE_FILE)
    connection.row_factory = sqlite3.Row
    rows = connection.execute(
        "SELECT seating_no, arabic_name, student_case_desc FROM students WHERE normalized_name LIKE ? LIMIT ?",
        (f"%{normalize_name(name)}%", limit),
    ).fetchall()
    connection.close()
    return [dict(row) for row in rows]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    if args.rebuild:
        import_results(force=True)
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))

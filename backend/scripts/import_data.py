#!/usr/bin/env python3
"""Streaming, idempotent importer: python scripts/import_data.py /data/results.xlsx"""
import argparse, csv, os, re, sys
from pathlib import Path
from dotenv import load_dotenv
from openpyxl import load_workbook
import psycopg

load_dotenv(Path(__file__).parents[2] / ".env")
TOTAL = float(os.getenv("TOTAL_MAX_DEGREE", "320")); BATCH = 10000
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
def clean(v): return "" if v is None else re.sub(r"\s+", " ", str(v).strip())
def number(v):
    try: return float(clean(v).translate(ARABIC_DIGITS).replace("٬", "").replace(",", "").replace("٫", "."))
    except ValueError: return None
def norm(v): return re.sub(r"\s+", " ", re.sub(r"[أإآٱ]", "ا", clean(v).lower()).replace("ى", "ي"))
def rows(path):
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f: yield from csv.DictReader(f)
    else:
        wb = load_workbook(path, read_only=True, data_only=True); ws = wb.active
        it = ws.iter_rows(values_only=True); headers = [clean(x) for x in next(it)]
        for row in it: yield dict(zip(headers, row))
def value(row, *names):
    return next((row.get(n) for n in names if n in row), None)
if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("file"); args = parser.parse_args(); path = Path(args.file)
    if not path.exists(): sys.exit(f"File not found: {path}")
    dsn = os.environ["DATABASE_SYNC_URL"]
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        cur.execute("TRUNCATE students")
        batch=[]; count=0
        sql = """INSERT INTO students (seating_no,arabic_name,normalized_name,total_degree,percentage,general_rank,student_case_desc)
                 VALUES (%s,%s,%s,%s,%s,NULL,%s)
                 ON CONFLICT (seating_no) DO UPDATE SET arabic_name=EXCLUDED.arabic_name,
                 normalized_name=EXCLUDED.normalized_name, total_degree=EXCLUDED.total_degree,
                 percentage=EXCLUDED.percentage, general_rank=NULL, student_case_desc=EXCLUDED.student_case_desc"""
        for row in rows(path):
            seat=clean(value(row,"seating_no","رقم الجلوس")).translate(ARABIC_DIGITS)
            name=clean(value(row,"arabic_name","الاسم الكامل","الاسم")); degree=number(value(row,"total_degree","مجموع الدرجات"))
            case=clean(value(row,"student_case_desc","حالة الطالب")) or "غير محدد"
            if not seat or not name: continue
            batch.append((seat,name,norm(name),degree,round(degree/TOTAL*100,2) if degree is not None else None,case))
            if len(batch)>=BATCH:
                cur.executemany(sql,batch); count+=len(batch); batch.clear(); print(f"Imported {count:,}")
        if batch: cur.executemany(sql,batch); count+=len(batch)
        cur.execute("UPDATE students s SET general_rank = x.rank FROM (SELECT seating_no, dense_rank() OVER (ORDER BY total_degree DESC) rank FROM students WHERE student_case_desc LIKE '%ناجح%' AND total_degree IS NOT NULL) x WHERE s.seating_no=x.seating_no")
        cur.execute("CREATE INDEX IF NOT EXISTS students_name_trgm_idx ON students USING GIN (normalized_name gin_trgm_ops)")
        conn.commit(); print(f"Done: {count:,} rows imported.")

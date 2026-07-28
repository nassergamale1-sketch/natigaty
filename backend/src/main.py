from contextlib import asynccontextmanager
import json, re
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi_limiter import FastAPILimiter
from fastapi_limiter.depends import RateLimiter
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import ORJSONResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from .config import CACHE_TTL, CORS_ORIGINS, REDIS_URL, TOTAL_MAX_DEGREE, TRUSTED_HOSTS
from .database import engine, SessionLocal
from .models import Base, Student

def normalize_arabic(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[أإآٱ]", "ا", value)
    value = re.sub(r"ى", "ي", value)
    return re.sub(r"\s+", " ", value)

def serialize(s: Student) -> dict:
    return {"seating_no": s.seating_no, "arabic_name": s.arabic_name, "total_degree": s.total_degree,
            "total_max_degree": TOTAL_MAX_DEGREE, "percentage": s.percentage, "general_rank": s.general_rank,
            "student_case_desc": s.student_case_desc, "is_successful": "ناجح" in s.student_case_desc}

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    app.state.redis = Redis.from_url(REDIS_URL, encoding="utf-8", decode_responses=True)
    await FastAPILimiter.init(app.state.redis, prefix="thanaweya-rate-limit")
    yield
    await app.state.redis.aclose()
    await engine.dispose()

app = FastAPI(title="نتيجة الثانوية العامة", default_response_class=ORJSONResponse, lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=TRUSTED_HOSTS)
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET"], allow_headers=["*"])

@app.get("/api/health")
async def health(): return {"status": "ok"}

@app.get("/api/results/{seating_no}", dependencies=[Depends(RateLimiter(times=30, seconds=60))])
async def result_by_seat(request: Request, seating_no: str):
    if not re.fullmatch(r"[0-9٠-٩]{4,16}", seating_no):
        raise HTTPException(422, "رقم الجلوس غير صحيح")
    seating_no = seating_no.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    key = f"seat:{seating_no}"
    try:
        if cached := await request.app.state.redis.get(key):
            return json.loads(cached)
    except RedisError:
        pass
    async with SessionLocal() as session:
        student = await session.get(Student, seating_no)
    if not student: raise HTTPException(404, "لم يتم العثور على النتيجة")
    response = serialize(student)
    try:
        await request.app.state.redis.setex(key, CACHE_TTL, json.dumps(response, ensure_ascii=False))
    except RedisError:
        pass
    return response

@app.get("/api/search", dependencies=[Depends(RateLimiter(times=20, seconds=60))])
async def search_by_name(name: str = Query(min_length=3, max_length=100), limit: int = Query(10, ge=1, le=20)):
    normalized = normalize_arabic(name)
    # Prefix search works with the trigram index created by the importer for large data sets.
    async with SessionLocal() as session:
        rows = (await session.scalars(select(Student).where(Student.normalized_name.contains(normalized)).limit(limit))).all()
    return [{"seating_no": r.seating_no, "arabic_name": r.arabic_name, "student_case_desc": r.student_case_desc} for r in rows]

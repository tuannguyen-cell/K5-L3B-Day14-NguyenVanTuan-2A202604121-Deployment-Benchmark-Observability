"""
Production AI Agent — Part 6 Final Project.

Kiểm tra đầy đủ trên Linux có Docker bằng:
    python check_production_ready.py

Chạy qua uvicorn app.main:app hoặc Docker Compose; state nằm trong Redis.
"""
import json
import logging
import time
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from redis import RedisError

from app.auth import verify_api_key
from app.config import settings
from app.cost_guard import check_budget, record_cost, release_reservation, PRICE_INPUT_PER_1K, PRICE_OUTPUT_PER_1K
from app.rate_limiter import check_rate_limit
from app.redis_client import r, redis_healthy
from utils.mock_llm import ask as llm_ask


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
        }
        for field in ("method", "path", "status", "duration_ms"):
            if hasattr(record, field):
                data[field] = getattr(record, field)
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False)


handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logging.basicConfig(
    level=settings.log_level,
    handlers=[handler],
    force=True,
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("startup")
    yield
    r.close()
    logger.info("shutdown_complete")


app = FastAPI(title="Production AI Agent", lifespan=lifespan)


@app.exception_handler(RedisError)
async def redis_error_handler(request: Request, error: RedisError):
    logger.error("redis_unavailable")
    return JSONResponse(status_code=503, content={"detail": "Storage unavailable"})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, error: Exception):
    logger.exception("request_failed")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.middleware("http")
async def log_requests(request: Request, call_next):
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        logger.info(
            "http_request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": status,
                "duration_ms": round(
                    (time.perf_counter() - started) * 1000, 2
                ),
            },
        )


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    if not redis_healthy():
        raise HTTPException(503, "Redis unavailable")
    return {"ready": True}


@app.post("/ask")
def ask(body: AskRequest, api_key: str = Depends(verify_api_key)):
    check_rate_limit(api_key)
    input_tokens = max(1, len(body.question.split()) * 2)
    estimate = (input_tokens * PRICE_INPUT_PER_1K + settings.max_tokens * PRICE_OUTPUT_PER_1K) / 1000
    reserved = check_budget(estimate)
    try:
        answer = llm_ask(body.question)
    except Exception:
        release_reservation(reserved)
        raise
    output_tokens = min(settings.max_tokens, max(1, len(answer.split()) * 2))
    cost = record_cost(input_tokens, output_tokens, reserved)
    return {"question": body.question, "answer": answer, "usage": {
        "input_tokens": input_tokens, "output_tokens": output_tokens, "cost_usd": cost,
    }}

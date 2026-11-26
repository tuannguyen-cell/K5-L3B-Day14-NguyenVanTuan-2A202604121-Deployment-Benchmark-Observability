"""
Cost guard (tiêu chí 8).

Yêu cầu:
  • Cộng dồn chi phí LLM (tính theo token) vào Redis
  • Tổng chi phí vượt DAILY_BUDGET_USD (hoặc MONTHLY_BUDGET_USD) → HTTP 402
"""

from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = settings.price_input_per_1k
PRICE_OUTPUT_PER_1K = settings.price_output_per_1k

_RESERVE = """
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local amount = tonumber(ARGV[1])
local budget = tonumber(ARGV[2])
if current >= budget or current + amount > budget then return 0 end
redis.call('INCRBYFLOAT', KEYS[1], ARGV[1])
redis.call('EXPIREAT', KEYS[1], ARGV[3])
return 1
"""


def _daily_key():
    now = datetime.now(timezone.utc)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return f"day14:{settings.environment}:cost:{now:%Y-%m-%d}", int(midnight.timestamp())


def _adjust(amount: float) -> None:
    key, expiry = _daily_key()
    with r.pipeline(transaction=True) as pipe:
        pipe.incrbyfloat(key, amount)
        pipe.expireat(key, expiry)
        pipe.execute()


def check_budget(estimated_cost: float = 0.0) -> float:
    """Reserve the estimate atomically before calling the mock LLM."""
    key, expiry = _daily_key()
    if not r.eval(_RESERVE, 1, key, estimated_cost, settings.daily_budget_usd, expiry):
        raise HTTPException(402, "Daily budget exhausted")
    return estimated_cost


def record_cost(input_tokens: int, output_tokens: int, reserved_cost: float = 0.0) -> float:
    """Replace the reserved estimate with simulated token usage."""
    cost = (input_tokens * PRICE_INPUT_PER_1K + output_tokens * PRICE_OUTPUT_PER_1K) / 1000
    _adjust(cost - reserved_cost)
    return cost


def release_reservation(reserved_cost: float) -> None:
    _adjust(-reserved_cost)

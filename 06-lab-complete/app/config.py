import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Environment của process được ưu tiên hơn file .env.
load_dotenv(
    Path(__file__).resolve().parents[1] / ".env",
    override=False,
)


@dataclass
class Settings:
    port: int = field(
        default_factory=lambda: int(os.getenv("PORT", "8000"))
    )
    environment: str = field(
        default_factory=lambda: os.getenv("ENVIRONMENT", "development")
    )
    agent_api_key: str = field(
        default_factory=lambda: os.getenv("AGENT_API_KEY", "")
    )
    redis_url: str = field(
        default_factory=lambda: os.getenv(
            "REDIS_URL", "redis://localhost:6379/0"
        )
    )
    rate_limit_per_minute: int = field(
        default_factory=lambda: int(
            os.getenv("RATE_LIMIT_PER_MINUTE", "10")
        )
    )
    daily_budget_usd: float = field(
        default_factory=lambda: float(
            os.getenv("DAILY_BUDGET_USD", "1.0")
        )
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper()
    )


    max_tokens: int = field(default_factory=lambda: int(os.getenv("MAX_TOKENS", "512")))
    price_input_per_1k: float = field(default_factory=lambda: float(os.getenv("PRICE_INPUT_PER_1K", "0.00015")))
    price_output_per_1k: float = field(default_factory=lambda: float(os.getenv("PRICE_OUTPUT_PER_1K", "0.0006")))


settings = Settings()

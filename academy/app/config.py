import os
from dataclasses import dataclass

DEFAULT_PRICE_URL = "https://api.gold-api.com/price/XAU"
DEFAULT_MARKET_DATA_DIR = "/srv/data/market"
DEFAULT_PRICE_CACHE_SECONDS = 60


@dataclass(frozen=True)
class Settings:
    price_url: str = DEFAULT_PRICE_URL
    price_cache_seconds: int = DEFAULT_PRICE_CACHE_SECONDS
    market_data_dir: str = DEFAULT_MARKET_DATA_DIR


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def get_settings() -> Settings:
    price_url = os.getenv("PRICE_URL", "").strip() or DEFAULT_PRICE_URL
    return Settings(
        price_url=price_url,
        price_cache_seconds=_env_int("PRICE_CACHE_SECONDS", DEFAULT_PRICE_CACHE_SECONDS),
        market_data_dir=os.getenv("MARKET_DATA_DIR", "").strip() or DEFAULT_MARKET_DATA_DIR,
    )

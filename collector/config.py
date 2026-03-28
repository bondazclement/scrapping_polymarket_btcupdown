from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(slots=True)
class Settings:
    gamma_base_url: str
    polymarket_ws_url: str
    binance_ws_url: str
    sample_interval_ms: int
    vol_window_ticks: int
    discovery_interval_seconds: int
    log_level: str
    data_dir: Path
    log_dir: Path


def load_settings() -> Settings:
    load_dotenv()
    root = Path.cwd()
    return Settings(
        gamma_base_url=os.getenv("GAMMA_BASE_URL", "https://gamma-api.polymarket.com"),
        polymarket_ws_url=os.getenv(
            "POLYMARKET_WS_URL", "wss://ws-subscriptions-clob.polymarket.com/ws/market"
        ),
        binance_ws_url=os.getenv("BINANCE_WS_URL", "wss://stream.binance.com:9443/ws/btcusdt@trade"),
        sample_interval_ms=int(os.getenv("SAMPLE_INTERVAL_MS", "500")),
        vol_window_ticks=int(os.getenv("VOL_WINDOW_TICKS", "120")),
        discovery_interval_seconds=int(os.getenv("DISCOVERY_INTERVAL_SECONDS", "20")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        data_dir=root / os.getenv("DATA_DIR", "data_5m"),
        log_dir=root / os.getenv("LOG_DIR", "logs"),
    )

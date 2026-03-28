from __future__ import annotations

import asyncio
import json
import random
import time

import websockets
from loguru import logger

from collector.volatility import RollingVolatility


class BinanceWsClient:
    def __init__(self, ws_url: str, vol_window_ticks: int) -> None:
        self._ws_url = ws_url
        self._vol = RollingVolatility(vol_window_ticks)
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self._stop.clear()
        self._task = asyncio.create_task(self._run(), name="binance-ws")

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            await self._task

    @property
    def spot(self) -> float | None:
        return self._vol.spot

    @property
    def inst_vol(self) -> float:
        return self._vol.inst_vol

    async def _run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            try:
                logger.bind(ws_binance=True).info("Connecting Binance WS")
                async with websockets.connect(self._ws_url, ping_interval=20, ping_timeout=20) as ws:
                    backoff = 1.0
                    while not self._stop.is_set():
                        started = time.perf_counter()
                        raw = await asyncio.wait_for(ws.recv(), timeout=15)
                        latency_ms = (time.perf_counter() - started) * 1000
                        logger.bind(ws_binance=True).debug("WS recv latency={:.2f}ms", latency_ms)
                        msg = json.loads(raw)
                        price = _safe_float(msg.get("p"))
                        if price is not None:
                            self._vol.push_price(price)
            except asyncio.TimeoutError:
                logger.bind(ws_binance=True).warning("Binance WS recv timeout; reconnecting")
            except Exception as exc:
                logger.bind(ws_binance=True).exception("Binance WS error: {}", exc)
            if self._stop.is_set():
                break
            sleep_for = min(backoff + random.random(), 15.0)
            logger.bind(ws_binance=True).warning("Binance WS reconnect in {:.1f}s", sleep_for)
            await asyncio.sleep(sleep_for)
            backoff = min(backoff * 2, 15.0)


def _safe_float(v: object) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None

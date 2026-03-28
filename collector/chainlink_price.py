from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx
from loguru import logger

class ChainlinkPriceClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(timeout=10.0)
        self._last_price: float | None = None
        self._last_ts: float | None = None
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None
        
        # Arbitrum One Chainlink BTC/USD Proxy
        self._rpc_url = "https://arb1.arbitrum.io/rpc"
        self._proxy_address = "0x6ce185860a4963106506C203335A2910413708e9"
        # Method: latestAnswer() -> int256
        self._data_payload = "0x50d25bcd"

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            await self._task
        await self._client.aclose()

    @property
    def spot(self) -> float | None:
        return self._last_price

    async def _run(self) -> None:
        while not self._stop.is_set():
            try:
                payload = {
                    "jsonrpc": "2.0",
                    "method": "eth_call",
                    "params": [
                        {"to": self._proxy_address, "data": self._data_payload},
                        "latest"
                    ],
                    "id": 1
                }
                resp = await self._client.post(self._rpc_url, json=payload)
                if resp.status_code == 200:
                    result = resp.json().get("result")
                    if result and result != "0x":
                        # Convert hex result to int and scale by 8 decimals
                        raw_val = int(result, 16)
                        # Chainlink prices are 8 decimals
                        self._last_price = raw_val / 1e8
                        self._last_ts = time.time()
                else:
                    logger.debug("Chainlink RPC error: status={}", resp.status_code)
            except Exception as e:
                logger.debug("Chainlink poll error: {}", e)
            
            # Poll every 500ms to stay in sync with sampling
            await asyncio.sleep(0.5)

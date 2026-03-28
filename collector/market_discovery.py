from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx
from loguru import logger

SLUG_RE = re.compile(r"^btc-updown-5m-(\d+)$")


@dataclass(slots=True)
class ActiveWindow:
    window_epoch: int
    slug: str
    event_id: str
    up_token_id: str
    down_token_id: str
    title: str


class GammaMarketDiscovery:
    def __init__(self, gamma_base_url: str) -> None:
        self._base = gamma_base_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=20.0)

    async def close(self) -> None:
        await self._client.aclose()

    async def fetch_active_window(self) -> ActiveWindow:
        now = int(time.time())
        offset = 0
        best: tuple[int, dict[str, Any], int] | None = None
        while offset <= 10000:
            resp = await self._client.get(
                f"{self._base}/events",
                params={"active": "true", "closed": "false", "limit": 500, "offset": offset},
            )
            resp.raise_for_status()
            items = resp.json()
            if not items:
                break
            for event in items:
                slug = event.get("slug", "")
                m = SLUG_RE.match(slug)
                if not m:
                    continue
                epoch = int(m.group(1))
                distance = abs(epoch - now)
                if best is None or distance < best[0]:
                    best = (distance, event, epoch)
            if len(items) < 500:
                break
            offset += 500

        if not best:
            raise RuntimeError("No active btc-updown-5m market found from Gamma.")

        _, event, epoch = best
        market = (event.get("markets") or [{}])[0]
        outcomes = _parse_json_list(market.get("outcomes"))
        token_ids = _parse_json_list(market.get("clobTokenIds"))
        if len(outcomes) != 2 or len(token_ids) != 2:
            raise RuntimeError(f"Invalid outcomes/token IDs for event={event.get('slug')}")

        outcome_to_token = {str(outcomes[i]).strip().lower(): str(token_ids[i]) for i in range(2)}
        up_token = outcome_to_token.get("up")
        down_token = outcome_to_token.get("down")
        if not up_token or not down_token:
            raise RuntimeError(f"Unable to map UP/DOWN outcomes for event={event.get('slug')}")

        window = ActiveWindow(
            window_epoch=epoch,
            slug=event.get("slug", ""),
            event_id=str(event.get("id", "")),
            up_token_id=up_token,
            down_token_id=down_token,
            title=event.get("title", ""),
        )
        logger.info(
            "Active window selected: {} (epoch={}) up={} down={}",
            window.slug,
            window.window_epoch,
            window.up_token_id,
            window.down_token_id,
        )
        return window


def _parse_json_list(raw: Any) -> list[Any]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        try:
            value = json.loads(raw)
            return value if isinstance(value, list) else []
        except json.JSONDecodeError:
            return []
    return []

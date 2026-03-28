from __future__ import annotations

import asyncio
import signal
import time
from datetime import datetime, timezone
from typing import deque

from loguru import logger
from rich.live import Live
from rich.panel import Panel
from rich.layout import Layout
from rich.table import Table
from rich.console import Console
from rich.text import Text

from collector.binance_ws import BinanceWsClient
from collector.config import Settings
from collector.csv_writer import WindowCsvWriter
from collector.market_discovery import ActiveWindow, GammaMarketDiscovery
from collector.polymarket_ws import PolymarketWsClient
from collector.chainlink_price import ChainlinkPriceClient

# Sparkline helper (simple ASCII chart)
def make_sparkline(data: list[float], width: int = 20) -> str:
    if not data:
        return "N/A"
    chars = " ▂▃▄▅▆▇█"
    min_val = min(data)
    max_val = max(data)
    if max_val == min_val:
        return chars[4] * len(data)
    res = []
    # Use only the last N values
    window = list(data)[-width:]
    for v in window:
        n = int((v - min_val) / (max_val - min_val) * (len(chars) - 1))
        res.append(chars[n])
    return "".join(res)

class CollectorRunner:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._stop_event = asyncio.Event()
        self._gamma = GammaMarketDiscovery(settings.gamma_base_url)
        self._csv = WindowCsvWriter(settings.data_dir)
        self._binance = BinanceWsClient(settings.binance_ws_url, settings.vol_window_ticks)
        self._chainlink = ChainlinkPriceClient()
        self._current_window: ActiveWindow | None = None
        self._poly: PolymarketWsClient | None = None
        self._strike_price: float | None = None
        
        # UI State
        self._btc_history = deque(maxlen=60)
        self._up_history = deque(maxlen=60)
        self._down_history = deque(maxlen=60)
        self._console = Console()

    async def run(self) -> None:
        self._install_signal_handlers()
        logger.info("Collector starting...")
        
        await self._binance.start()
        await self._chainlink.start()
        await self._set_or_rotate_window(force=True)

        layout = self._make_layout()
        # Ensure we don't spam logs in the middle of the Live UI
        logger.remove() # Temporary disable console logs during Live UI
        
        with Live(layout, refresh_per_second=4, console=self._console, transient=False) as live:
            sample_task = asyncio.create_task(self._sampling_loop(live), name="sampling-loop")
            rotate_task = asyncio.create_task(self._window_rotate_loop(), name="window-rotate-loop")
            
            await self._stop_event.wait()
            
            sample_task.cancel()
            rotate_task.cancel()
            await asyncio.gather(sample_task, rotate_task, return_exceptions=True)

        # Restore logging for shutdown
        from collector.logging_setup import setup_logging
        setup_logging(self._settings.log_dir, self._settings.log_level)
        
        if self._poly:
            await self._poly.stop()
        await self._binance.stop()
        await self._chainlink.stop()
        await self._gamma.close()
        self._csv.close()
        logger.info("Collector stopped cleanly.")

    def _make_layout(self) -> Layout:
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="main", ratio=1),
            Layout(name="footer", size=3)
        )
        layout["main"].split_row(
            Layout(name="stats", ratio=1),
            Layout(name="charts", ratio=2)
        )
        return layout

    def _update_layout(self, layout: Layout):
        win = self._current_window
        slug = win.slug if win else "Searching..."
        
        # Header
        target_str = f"${self._strike_price:,.2f}" if self._strike_price else "Waiting for Spot..."
        layout["header"].update(Panel(
            Text.assemble(
                ("Polymarket BTC 5m Tracker ", "bold cyan"),
                (f"| Window: {slug} ", "green"),
                (f"| Strike Price: {target_str}", "yellow bold")
            ),
            border_style="bright_blue"
        ))
        
        # Stats
        st = Table.grid(expand=True)
        cl_spot = f"${self._chainlink.spot:,.2f}" if self._chainlink.spot else "..."
        bin_spot = f"${self._binance.spot:,.2f}" if self._binance.spot else "..."
        
        st.add_row("Chainlink BTC Spot:", f"[bold white]{cl_spot}[/bold white]")
        st.add_row("Binance BTC Spot:", f"[dim]{bin_spot}[/dim]")
        st.add_row("Instant Volatility:", f"[magenta]{self._binance.inst_vol:.6f}[/magenta]")
        st.add_row(" ")
        
        up_p = "N/A"
        down_p = "N/A"
        if self._up_history: up_p = f"{self._up_history[-1]:.2f}$"
        if self._down_history: down_p = f"{self._down_history[-1]:.2f}$"
        
        st.add_row("UP Token (Last):", f"[bold green]{up_p}[/bold green]")
        st.add_row("DOWN Token (Last):", f"[bold red]{down_p}[/bold red]")
        
        layout["stats"].update(Panel(st, title="[bold]Market Status[/bold]", border_style="cyan"))
        
        # Charts
        ct = Table.grid(expand=True)
        # Sparklines use the last 50 points
        ct.add_row("BTC Spot Trend (Chainlink):", make_sparkline(list(self._btc_history), 50))
        ct.add_row("UP Token Price Trend:", f"[green]{make_sparkline(list(self._up_history), 50)}[/green]")
        ct.add_row("DOWN Token Price Trend:", f"[red]{make_sparkline(list(self._down_history), 50)}[/red]")
        
        # Progress indication
        diff = 0
        if self._chainlink.spot and self._strike_price:
            diff = self._chainlink.spot - self._strike_price
        diff_str = f"{'+' if diff >= 0 else ''}{diff:.2f}"
        color = "green" if diff >= 0 else "red"
        
        ct.add_row(" ")
        ct.add_row("Relative to Strike:", f"[{color}]{diff_str} USD[/{color}]")
        
        layout["charts"].update(Panel(ct, title="[bold]Live Visualisation[/bold]", border_style="green"))

        # Footer
        now = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
        layout["footer"].update(Panel(
            Text.assemble(
                (f"Time: {now} ", "dim"),
                (f"| Samples logged: {len(self._btc_history)} ", "dim"),
                ("| CTRL+C TO STOP & SAVE", "bold red blink")
            ),
            border_style="dim"
        ))

    async def _window_rotate_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                await self._set_or_rotate_window(force=False)
            except Exception as exc:
                # We can't log to console easily during Live, but app.log still works
                pass
            await asyncio.sleep(self._settings.discovery_interval_seconds)

    async def _set_or_rotate_window(self, force: bool) -> None:
        new_window = await self._gamma.fetch_active_window()
        changed = (
            force
            or self._current_window is None
            or new_window.window_epoch != self._current_window.window_epoch
        )
        if not changed:
            return

        if self._poly:
            await self._poly.stop()
        
        self._poly = PolymarketWsClient(
            self._settings.polymarket_ws_url, new_window.up_token_id, new_window.down_token_id
        )
        await self._poly.start()
        self._csv.rotate_if_needed(new_window.window_epoch)
        self._current_window = new_window
        self._strike_price = None # Reset to capture fresh spot
        self._up_history.clear()
        self._down_history.clear()

    async def _sampling_loop(self, live: Live) -> None:
        interval = self._settings.sample_interval_ms / 1000.0
        next_tick = time.monotonic()
        while not self._stop_event.is_set():
            if not self._poly or not self._current_window:
                await asyncio.sleep(0.1)
                continue
            
            # 1. Snapshots
            snapshot = await self._poly.snapshot()
            up = snapshot.get(self._current_window.up_token_id)
            down = snapshot.get(self._current_window.down_token_id)
            
            spot = self._chainlink.spot
            if spot is None:
                spot = self._binance.spot
            
            # 2. Strike Capture
            if self._strike_price is None and spot is not None:
                self._strike_price = spot
            
            # 3. Update histories
            if spot: self._btc_history.append(spot)
            if up and up.price: self._up_history.append(up.price)
            if down and down.price: self._down_history.append(down.price)
            
            # 4. Write CSV
            now_ms = int(time.time() * 1000)
            row = [
                now_ms,
                self._csv.format_ts(now_ms),
                self._current_window.window_epoch,
                self._current_window.slug,
                self._strike_price,
                up.price if up and up.price else None,
                down.price if down and down.price else None,
                spot,
                self._binance.inst_vol,
            ]
            self._csv.write_row(row)
            
            # 5. Refresh UI
            self._update_layout(live.get_renderable())
            
            next_tick += interval
            sleep_for = max(0.0, next_tick - time.monotonic())
            await asyncio.sleep(sleep_for)

    def _install_signal_handlers(self) -> None:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, self._stop_event.set)
            except NotImplementedError:
                pass

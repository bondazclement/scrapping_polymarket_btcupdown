from __future__ import annotations

import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

import httpx
import typer
import websockets.sync.client
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm, IntPrompt

console = Console()
app = typer.Typer(help="Interactive install wizard for Polymarket BTC 5m collector")


def _run(cmd: list[str], cwd: Path | None = None) -> None:
    subprocess.run(cmd, check=True, cwd=str(cwd) if cwd else None)


def _check_connectivity(gamma_url: str, poly_ws: str, binance_ws: str) -> None:
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
        progress.add_task(description="Testing Gamma HTTP...", total=None)
        resp = httpx.get(f"{gamma_url.rstrip('/')}/events", params={"active": "true", "closed": "false", "limit": 1}, timeout=15)
        resp.raise_for_status()
        progress.add_task(description="Testing Polymarket WS...", total=None)
        with websockets.sync.client.connect(poly_ws, open_timeout=10, close_timeout=3) as ws:
            ws.send('{"type":"market","assets_ids":[],"custom_feature_enabled":true}')
        progress.add_task(description="Testing Binance WS...", total=None)
        with websockets.sync.client.connect(binance_ws, open_timeout=10, close_timeout=3):
            pass


@app.command()
def wizard() -> None:
    project_dir = Path.cwd()
    console.print(Panel.fit("[bold cyan]Polymarket BTC 5m Installer[/bold cyan]"))
    console.print(f"Project: [bold]{project_dir}[/bold]")

    if sys.version_info < (3, 10):
        raise typer.Exit("Python 3.10+ required.")
    console.print("[green]Python version OK[/green]")

    venv_dir = project_dir / ".venv"
    if venv_dir.exists():
        if Confirm.ask(".venv exists. Recreate it?", default=False):
            shutil.rmtree(venv_dir)
    if not venv_dir.exists():
        console.print("Creating virtualenv...")
        venv.create(venv_dir, with_pip=True)

    python_bin = venv_dir / "bin" / "python"
    pip_bin = venv_dir / "bin" / "pip"
    if not python_bin.exists():
        raise typer.Exit("Could not find .venv/bin/python")

    console.print("Installing dependencies...")
    _run([str(pip_bin), "install", "--upgrade", "pip"], cwd=project_dir)
    _run([str(pip_bin), "install", "-e", "."], cwd=project_dir)

    sample_ms = IntPrompt.ask("Sampling interval (ms)", default=500)
    vol_ticks = IntPrompt.ask("Volatility window (ticks)", default=120)
    discovery = IntPrompt.ask("Discovery refresh interval (seconds)", default=20)

    env_path = project_dir / ".env"
    env_text = (
        "GAMMA_BASE_URL=https://gamma-api.polymarket.com\n"
        "POLYMARKET_WS_URL=wss://ws-subscriptions-clob.polymarket.com/ws/market\n"
        "BINANCE_WS_URL=wss://stream.binance.com:9443/ws/btcusdt@trade\n"
        f"SAMPLE_INTERVAL_MS={sample_ms}\n"
        f"VOL_WINDOW_TICKS={vol_ticks}\n"
        f"DISCOVERY_INTERVAL_SECONDS={discovery}\n"
        "LOG_LEVEL=INFO\n"
        "DATA_DIR=data_5m\n"
        "LOG_DIR=logs\n"
    )
    env_path.write_text(env_text, encoding="utf-8")
    console.print(f"[green]Wrote {env_path}[/green]")

    if Confirm.ask("Run connectivity tests now?", default=True):
        _check_connectivity(
            "https://gamma-api.polymarket.com",
            "wss://ws-subscriptions-clob.polymarket.com/ws/market",
            "wss://stream.binance.com:9443/ws/btcusdt@trade",
        )
        console.print("[green]Connectivity tests passed.[/green]")

    run_cmd = f"{python_bin} -m collector.cli run"
    console.print(Panel.fit(f"[bold green]Install complete[/bold green]\nRun collector:\n[bold]{run_cmd}[/bold]"))

    if Confirm.ask("Start collector now?", default=False):
        os.execv(str(python_bin), [str(python_bin), "-m", "collector.cli", "run"])


if __name__ == "__main__":
    wizard()

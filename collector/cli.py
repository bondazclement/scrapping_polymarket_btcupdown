import asyncio
import sys

import typer
from rich.console import Console

from collector.config import load_settings
from collector.logging_setup import setup_logging
from collector.runner import CollectorRunner

app = typer.Typer(help="Polymarket BTC Up/Down 5m collector")
console = Console()


@app.command()
def run() -> None:
    """Start the data collector."""
    settings = load_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    setup_logging(settings.log_dir, settings.log_level)
    console.print("[bold green]Starting collector...[/bold green]")
    runner = CollectorRunner(settings)
    asyncio.run(runner.run())


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "run":
        run()
    elif len(sys.argv) == 1:
        run()
    else:
        app()

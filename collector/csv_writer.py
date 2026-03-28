from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO


CSV_HEADER = [
    "timestamp_ms",
    "readable_ts", # jj/mm/aaaa -- hh:mm:ss:ms
    "window_epoch",
    "window_slug",
    "strike_price", # Prix à battre (au debut de la fenetre)
    "up_last_price",
    "down_last_price",
    "btc_spot_chainlink",
    "btc_inst_vol",
]


class WindowCsvWriter:
    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._current_epoch: int | None = None
        self._file: TextIO | None = None
        self._writer: csv.writer | None = None

    def rotate_if_needed(self, window_epoch: int) -> None:
        if self._current_epoch == window_epoch:
            return
        self.close()
        path = self._data_dir / f"btc_{window_epoch}.csv"
        self._file = path.open("a", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        if path.stat().st_size == 0:
            self._writer.writerow(CSV_HEADER)
            self._file.flush()
        self._current_epoch = window_epoch

    def write_row(self, row: list[object]) -> None:
        if not self._writer or not self._file:
            raise RuntimeError("CSV writer is not initialized.")
        self._writer.writerow(row)
        self._file.flush()

    def format_ts(self, ts_ms: int) -> str:
        dt = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc)
        # jj/mm/aaaa -- hh:mm:ss:ms
        return dt.strftime("%d/%m/%Y -- %H:%M:%S") + f":{int(ts_ms % 1000):03d}"

    def close(self) -> None:
        if self._file:
            self._file.close()
            self._file = None
            self._writer = None
            self._current_epoch = None

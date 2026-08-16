"""Binance monthly 1-minute klines, cached as CSV.

data.binance.vision is archival and free. No API key. Delisted symbols stay up,
which is why UST is still here. Quotes are USDT/BUSD, never USD.

The venv's OpenSSL often cannot see macOS certs, so TLS goes through certifi.
"""

from __future__ import annotations

import csv
import io
import ssl
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

import certifi
import numpy as np
from numpy.typing import NDArray

VISION = "https://data.binance.vision/data/spot/monthly/klines"

# Binance's monthly CSV has no header. Names below follow their documented order.
_RAW_COLUMNS = (
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "n_trades",
    "taker_buy_base",
    "taker_buy_quote",
    "ignore",
)
_KEEP = ("open_time", "open", "high", "low", "close", "volume")


@dataclass(frozen=True)
class Archive:
    """One monthly kline zip on data.binance.vision."""

    symbol: str
    year: int
    month: int
    interval: str = "1m"

    @property
    def stem(self) -> str:
        return f"{self.symbol}-{self.interval}-{self.year:04d}-{self.month:02d}"

    @property
    def url(self) -> str:
        return f"{VISION}/{self.symbol}/{self.interval}/{self.stem}.zip"

    @property
    def csv_name(self) -> str:
        return f"{self.stem}.csv"


@dataclass(frozen=True)
class Klines:
    """OHLC bars. `open_time_ms` is Binance's millisecond open time."""

    symbol: str
    open_time_ms: NDArray[np.integer]
    open: NDArray[np.floating]
    high: NDArray[np.floating]
    low: NDArray[np.floating]
    close: NDArray[np.floating]
    volume: NDArray[np.floating]
    source: str

    @property
    def times_s(self) -> NDArray[np.floating]:
        return self.open_time_ms.astype(np.float64) / 1000.0


#: Months that cover the two runs used for the |beta| estimate.
KNOWN: tuple[Archive, ...] = (
    Archive("USTBUSD", 2022, 4),
    Archive("USTBUSD", 2022, 5),
    Archive("USTUSDT", 2022, 4),
    Archive("USTUSDT", 2022, 5),
    Archive("USDCUSDT", 2023, 3),
)


def default_data_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "data" / "klines"


def read_klines(path: Path, symbol: str) -> Klines:
    """Load a cached CSV written by `fetch_archive`."""
    times: list[int] = []
    opens: list[float] = []
    highs: list[float] = []
    lows: list[float] = []
    closes: list[float] = []
    volumes: list[float] = []
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            times.append(int(row["open_time"]))
            opens.append(float(row["open"]))
            highs.append(float(row["high"]))
            lows.append(float(row["low"]))
            closes.append(float(row["close"]))
            volumes.append(float(row["volume"]))
    if not times:
        raise ValueError(f"{path} has no rows")
    return Klines(
        symbol=symbol,
        open_time_ms=np.asarray(times, dtype=np.int64),
        open=np.asarray(opens, dtype=np.float64),
        high=np.asarray(highs, dtype=np.float64),
        low=np.asarray(lows, dtype=np.float64),
        close=np.asarray(closes, dtype=np.float64),
        volume=np.asarray(volumes, dtype=np.float64),
        source=str(path),
    )


def write_klines(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(_KEEP))
        writer.writeheader()
        writer.writerows(rows)


def parse_binance_csv(raw: bytes) -> list[dict[str, str]]:
    """Turn the headerless monthly file into the columns we keep."""
    text = raw.decode("utf-8")
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split(",")
        if len(parts) < 6:
            raise ValueError(f"short kline row: {line!r}")
        named = dict(zip(_RAW_COLUMNS, parts, strict=False))
        rows.append({key: named[key] for key in _KEEP})
    return rows


def fetch_archive(
    archive: Archive,
    dest_dir: Path | None = None,
    *,
    timeout: float = 60.0,
) -> Path:
    """Download one month if the CSV is not already cached. Returns the CSV path."""
    dest = dest_dir or default_data_dir()
    out = dest / archive.csv_name
    if out.exists():
        return out
    request = urllib.request.Request(archive.url, headers={"User-Agent": "pegbudget/0.1"})
    context = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(request, context=context, timeout=timeout) as resp:
        blob = resp.read()
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = zf.namelist()
        if not names:
            raise ValueError(f"empty zip at {archive.url}")
        raw = zf.read(names[0])
    write_klines(out, parse_binance_csv(raw))
    return out


def load_archive(archive: Archive, data_dir: Path | None = None) -> Klines:
    path = (data_dir or default_data_dir()) / archive.csv_name
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing. Run python -m pegbudget.data once.")
    return read_klines(path, symbol=archive.symbol)


def fetch_known(data_dir: Path | None = None) -> list[Path]:
    dest = data_dir or default_data_dir()
    return [fetch_archive(archive, dest) for archive in KNOWN]


def caches_present(data_dir: Path | None = None) -> bool:
    dest = data_dir or default_data_dir()
    return all((dest / archive.csv_name).exists() for archive in KNOWN)


__all__ = [
    "KNOWN",
    "Archive",
    "Klines",
    "caches_present",
    "default_data_dir",
    "fetch_archive",
    "fetch_known",
    "load_archive",
    "parse_binance_csv",
    "read_klines",
    "write_klines",
]


if __name__ == "__main__":
    for path in fetch_known():
        print(path)

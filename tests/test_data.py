"""The fetcher has to produce a file the estimator can read, without hitting the network."""

from __future__ import annotations

from pathlib import Path

import pytest

from pegbudget.data import Archive, parse_binance_csv, read_klines, write_klines


def test_archive_url_matches_binance_vision_layout() -> None:
    archive = Archive("USTBUSD", 2022, 5)
    assert archive.stem == "USTBUSD-1m-2022-05"
    assert archive.url == (
        "https://data.binance.vision/data/spot/monthly/klines/USTBUSD/1m/USTBUSD-1m-2022-05.zip"
    )


def test_parse_binance_csv_keeps_ohlc(tmp_path: Path) -> None:
    raw = (
        b"1651363200000,1.001,1.002,0.999,1.0005,12.5,1651363259999,13,4,1,1,0\n"
        b"1651363260000,1.0005,1.001,0.998,0.999,8.0,1651363319999,8,3,1,1,0\n"
    )
    rows = parse_binance_csv(raw)
    assert [r["close"] for r in rows] == ["1.0005", "0.999"]
    path = tmp_path / "sample.csv"
    write_klines(path, rows)
    klines = read_klines(path, symbol="USTBUSD")
    assert klines.symbol == "USTBUSD"
    assert klines.close.tolist() == [1.0005, 0.999]
    assert klines.times_s[0] == pytest.approx(1651363200.0)


def test_load_missing_archive_explains_what_to_run(tmp_path: Path) -> None:
    from pegbudget.data import load_archive

    with pytest.raises(FileNotFoundError, match="python -m pegbudget.data"):
        load_archive(Archive("USTBUSD", 2022, 5), data_dir=tmp_path)

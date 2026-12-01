"""Kursdaten und News.

Standard: yfinance (kostenlos, Tagesdaten, ohne Konto). Für Tests und wenn
Yahoo nicht erreichbar ist: synthetische Kurse (OFFLINE=1 oder --offline).
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

CACHE_DIR = Path(os.getenv("DATA_DIR", "data")) / "cache"


def offline() -> bool:
    return os.getenv("OFFLINE", "").strip().lower() in ("1", "true", "yes")


def synthetic_history(ticker: str, start: str, end: str) -> pd.DataFrame:
    """Geometrische Brownsche Bewegung mit leichtem Trend, reproduzierbar pro Ticker."""
    days = pd.bdate_range(start, end)
    seed = sum(ord(c) for c in ticker) * 7919
    rng = np.random.default_rng(seed)
    drift = 0.0003 + (seed % 7) * 0.00005
    vol = 0.012 + (seed % 5) * 0.002
    rets = rng.normal(drift, vol, len(days))
    close = 100 * np.exp(np.cumsum(rets))
    open_ = close * (1 + rng.normal(0, vol / 4, len(days)))
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, vol / 3, len(days))))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, vol / 3, len(days))))
    volume = rng.integers(1_000_000, 5_000_000, len(days))
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume}, index=days
    )


def history(ticker: str, start: str, end: str | None = None) -> pd.DataFrame:
    """Tageskerzen [start, end] mit Spalten open/high/low/close/volume."""
    end = end or date.today().isoformat()
    if offline():
        return synthetic_history(ticker, start, end)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = CACHE_DIR / f"{ticker}_{start}_{end}.csv"
    if cache.exists() and end < date.today().isoformat():
        return pd.read_csv(cache, index_col=0, parse_dates=True)
    import yfinance as yf

    end_excl = (pd.Timestamp(end) + timedelta(days=1)).date().isoformat()
    df = yf.download(ticker, start=start, end=end_excl, auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise RuntimeError(f"Keine Kursdaten für {ticker} von Yahoo erhalten")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    df.index = pd.to_datetime(df.index).tz_localize(None)
    df.to_csv(cache)
    return df


def latest_price(ticker: str) -> float:
    start = (date.today() - timedelta(days=10)).isoformat()
    return float(history(ticker, start)["close"].iloc[-1])


def news(ticker: str, limit: int = 10) -> list[dict]:
    """Aktuelle Schlagzeilen (nur live, nicht historisch) über yfinance."""
    if offline():
        return [{"title": f"(offline) keine echten News für {ticker}", "publisher": "", "date": ""}]
    import yfinance as yf

    items = yf.Ticker(ticker).news or []
    out = []
    for it in items[:limit]:
        c = it.get("content", it)
        out.append(
            {
                "title": c.get("title", ""),
                "summary": (c.get("summary") or "")[:400],
                "publisher": (c.get("provider") or {}).get("displayName", c.get("publisher", "")),
                "date": c.get("pubDate", c.get("providerPublishTime", "")),
            }
        )
    return out

"""Ein paar klassische Kennzahlen, die Strategien und Agenten nutzen."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n).mean()


def rsi(s: pd.Series, n: int = 14) -> pd.Series:
    delta = s.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    down = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / down.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(50)


def momentum(s: pd.Series, n: int) -> pd.Series:
    return s / s.shift(n) - 1


def volatility(s: pd.Series, n: int = 20) -> pd.Series:
    return s.pct_change().rolling(n).std() * np.sqrt(252)


def snapshot(df: pd.DataFrame) -> dict:
    """Kompakte Zusammenfassung des letzten Tages, für LLM-Agenten."""
    c = df["close"]
    last = float(c.iloc[-1])

    def val(x):
        v = x.iloc[-1]
        return None if pd.isna(v) else round(float(v), 4)

    return {
        "date": str(df.index[-1].date()),
        "close": round(last, 2),
        "sma20": val(sma(c, 20)),
        "sma50": val(sma(c, 50)),
        "sma200": val(sma(c, 200)),
        "rsi14": val(rsi(c, 14)),
        "return_1m": val(momentum(c, 21)),
        "return_3m": val(momentum(c, 63)),
        "return_12m": val(momentum(c, 252)),
        "volatility_20d_annual": val(volatility(c, 20)),
        "high_52w": round(float(c.tail(252).max()), 2),
        "low_52w": round(float(c.tail(252).min()), 2),
    }

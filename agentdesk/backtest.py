"""Einfacher Tages-Backtest (long-only) und Kennzahlen.

Logik: Zielgewicht w[t] wird am Schluss von Tag t festgelegt und gilt für die
Rendite von Tag t+1. Kosten fallen pro Umschichtung an (in Basispunkten).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Result:
    name: str
    ticker: str
    equity: pd.Series
    weights: pd.Series
    total_return: float
    cagr: float
    sharpe: float
    max_drawdown: float
    trades: int
    exposure: float

    def row(self) -> dict:
        return {
            "strategie": self.name,
            "ticker": self.ticker,
            "rendite": round(self.total_return * 100, 1),
            "cagr": round(self.cagr * 100, 1),
            "sharpe": round(self.sharpe, 2),
            "max_dd": round(self.max_drawdown * 100, 1),
            "trades": self.trades,
            "investiert": round(self.exposure * 100, 0),
        }


def run(df: pd.DataFrame, weights: pd.Series, name: str, ticker: str,
        cost_bps: float = 5.0, start_cash: float = 10_000.0) -> Result:
    w = weights.reindex(df.index).ffill().fillna(0.0).clip(0.0, 1.0)  # nie short, nie gehebelt
    rets = df["close"].pct_change().fillna(0.0)
    held = w.shift(1).fillna(0.0)
    turnover = held.diff().abs().fillna(held.abs())
    strat = held * rets - turnover * cost_bps / 10_000
    equity = start_cash * (1 + strat).cumprod()
    years = max((df.index[-1] - df.index[0]).days / 365.25, 1e-9)
    total = float(equity.iloc[-1] / start_cash - 1)
    cagr = float((1 + total) ** (1 / years) - 1) if total > -1 else -1.0
    sd = strat.std()
    sharpe = float(strat.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0
    dd = float((equity / equity.cummax() - 1).min())
    trades = int((held.diff().fillna(0) != 0).sum())
    return Result(name, ticker, equity, w, total, cagr, sharpe, dd, trades, float(held.mean()))


def leaderboard(results: list[Result]) -> pd.DataFrame:
    rows = [r.row() for r in results]
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values(["sharpe", "rendite"], ascending=False).reset_index(drop=True)


def to_markdown(df: pd.DataFrame) -> str:
    if df.empty:
        return "(keine Ergebnisse)"
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)

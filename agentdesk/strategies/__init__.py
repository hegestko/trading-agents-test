"""Klassische, regelbasierte Strategien aus bekannten Papers (alle nur long).

Jede Strategie liefert für jeden Tag ein Zielgewicht zwischen 0 (nichts) und
1 (voll investiert). Das Signal vom Tagesschluss gilt ab dem nächsten Tag.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import pandas as pd

from agentdesk.indicators import momentum, rsi, sma


@dataclass
class Strategy:
    name: str
    title: str
    paper: str
    idea: str
    weights: Callable[[pd.DataFrame], pd.Series]


def _buy_hold(df: pd.DataFrame) -> pd.Series:
    return pd.Series(1.0, index=df.index)


def _golden_cross(df: pd.DataFrame) -> pd.Series:
    c = df["close"]
    return (sma(c, 50) > sma(c, 200)).astype(float)


def _faber_trend(df: pd.DataFrame) -> pd.Series:
    c = df["close"]
    return (c > sma(c, 200)).astype(float)


def _tsmom(df: pd.DataFrame) -> pd.Series:
    # 12-Monats-Rendite ohne den letzten Monat (klassische Variante)
    c = df["close"]
    mom = c.shift(21) / c.shift(252) - 1
    return (mom > 0).astype(float)


def _rsi2(df: pd.DataFrame) -> pd.Series:
    c = df["close"]
    r = rsi(c, 2)
    above_trend = c > sma(c, 200)
    entry = (r < 10) & above_trend
    exit_ = c > sma(c, 5)
    w, holding = [], False
    for e, x in zip(entry, exit_):
        if not holding and e:
            holding = True
        elif holding and x:
            holding = False
        w.append(1.0 if holding else 0.0)
    return pd.Series(w, index=df.index)


def _dual_momentum_abs(df: pd.DataFrame) -> pd.Series:
    # Absolute Momentum nach Antonacci, vereinfacht auf ein Asset
    c = df["close"]
    return (momentum(c, 252) > 0.0).astype(float)


STRATEGIES: dict[str, Strategy] = {
    s.name: s
    for s in [
        Strategy("buy_hold", "Kaufen und halten", "Vergleichsmaßstab",
                 "Immer voll investiert. Jede Strategie muss das erst mal schlagen.", _buy_hold),
        Strategy("golden_cross", "Golden Cross 50/200", "Brock, Lakonishok & LeBaron (1992), Simple Technical Trading Rules",
                 "Investiert, solange der 50-Tage-Schnitt über dem 200-Tage-Schnitt liegt.", _golden_cross),
        Strategy("faber_trend", "Trendfilter 200 Tage", "Faber (2007), A Quantitative Approach to Tactical Asset Allocation",
                 "Investiert, solange der Kurs über dem 200-Tage-Schnitt liegt. Spart große Abstürze, kostet etwas Rendite.", _faber_trend),
        Strategy("tsmom", "Zeitreihen-Momentum 12-1", "Moskowitz, Ooi & Pedersen (2012), Time Series Momentum",
                 "Investiert, wenn die Rendite der letzten 12 Monate (ohne letzten Monat) positiv ist.", _tsmom),
        Strategy("rsi2", "RSI(2) Rücksetzer kaufen", "Connors & Alvarez (2009), Short Term Trading Strategies That Work",
                 "Kauft starke Kurzzeit-Rücksetzer im Aufwärtstrend und verkauft beim ersten Erholungstag.", _rsi2),
        Strategy("abs_momentum", "Absolutes Momentum", "Antonacci (2013), Absolute Momentum",
                 "Investiert, wenn das Asset über 12 Monate gestiegen ist, sonst Cash.", _dual_momentum_abs),
    ]
}


def all_strategies(store=None) -> dict[str, Strategy]:
    """Eingebaute Strategien plus die im Dashboard angelegten Regel-Strategien."""
    out = dict(STRATEGIES)
    if store is None:
        return out
    from agentdesk.strategies.rules import weights_from_spec

    for row in store.strategies():
        if row["kind"] == "rules" and row["spec"]:
            spec = row["spec"]
            out[row["name"]] = Strategy(row["name"], row["title"] or row["name"], row["paper"] or "eigene Idee",
                                        row["idea"] or "", lambda df, spec=spec: weights_from_spec(df, spec))
    return out


def sync_builtin(store) -> None:
    """Eingebaute Strategien ins Archiv schreiben, damit das Dashboard sie kennt."""
    for s in STRATEGIES.values():
        store.upsert_strategy(s.name, s.title, s.paper, s.idea, "builtin")

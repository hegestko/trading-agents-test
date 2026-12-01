"""Eigene Strategien ohne Programmieren: Regeln als JSON (so legt das Dashboard sie an).

Beispiel:
{
  "entry": [{"left": "close", "op": ">", "right": "sma:200"},
            {"left": "rsi:2", "op": "<", "right": 10}],
  "exit":  [{"left": "close", "op": ">", "right": "sma:5"}]
}

Einstieg, wenn ALLE entry-Regeln stimmen. Ausstieg, wenn EINE exit-Regel stimmt.
Ohne exit-Regeln: raus, sobald die entry-Regeln nicht mehr alle stimmen.

Bausteine:
  close        Schlusskurs
  sma:N        gleitender Durchschnitt über N Tage
  ema:N        exponentieller Durchschnitt über N Tage
  rsi:N        Relative Stärke (0 bis 100), unter 30 gilt als überverkauft
  mom:N        Rendite der letzten N Tage (0.1 = plus 10 %)
  high:N       höchster Schlusskurs der letzten N Tage (ohne heute)
  low:N        tiefster Schlusskurs der letzten N Tage (ohne heute)
  vol:N        Schwankung (annualisiert) der letzten N Tage
  Zahl         z. B. 30 oder 0.05
Es wird kein Code ausgeführt, nur diese Bausteine. So kann über das Dashboard nichts
Gefährliches auf den Server gelangen.
"""

from __future__ import annotations

import pandas as pd

from agentdesk.indicators import momentum, rsi, sma, volatility

OPS = {">": lambda a, b: a > b, "<": lambda a, b: a < b, ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}
BLOCKS = ["close", "sma:N", "ema:N", "rsi:N", "mom:N", "high:N", "low:N", "vol:N"]


def series(df: pd.DataFrame, token) -> pd.Series:
    c = df["close"]
    if isinstance(token, (int, float)):
        return pd.Series(float(token), index=df.index)
    t = str(token).strip().lower()
    try:
        return pd.Series(float(t), index=df.index)
    except ValueError:
        pass
    if t == "close":
        return c
    name, _, n = t.partition(":")
    if not n.isdigit() or not (1 <= int(n) <= 400):
        raise ValueError(f"Unbekannter Baustein: {token}")
    n = int(n)
    if name == "sma":
        return sma(c, n)
    if name == "ema":
        return c.ewm(span=n, adjust=False).mean()
    if name == "rsi":
        return rsi(c, n)
    if name == "mom":
        return momentum(c, n)
    if name == "high":
        return c.shift(1).rolling(n).max()
    if name == "low":
        return c.shift(1).rolling(n).min()
    if name == "vol":
        return volatility(c, n)
    raise ValueError(f"Unbekannter Baustein: {token}")


def _all(df: pd.DataFrame, conds: list[dict]) -> pd.Series:
    out = pd.Series(True, index=df.index)
    for cnd in conds:
        op = OPS.get(cnd["op"])
        if op is None:
            raise ValueError(f"Unbekannter Vergleich: {cnd['op']}")
        a, b = series(df, cnd["left"]), series(df, cnd["right"])
        out &= op(a, b).fillna(False)
    return out


def _any(df: pd.DataFrame, conds: list[dict]) -> pd.Series:
    out = pd.Series(False, index=df.index)
    for cnd in conds:
        out |= _all(df, [cnd])
    return out


def validate(spec: dict) -> None:
    if not spec.get("entry"):
        raise ValueError("Mindestens eine Einstiegsregel nötig")
    df = pd.DataFrame({"close": [1.0, 2.0, 3.0]}, index=pd.bdate_range("2020-01-01", periods=3))
    weights_from_spec(df, spec)


def weights_from_spec(df: pd.DataFrame, spec: dict) -> pd.Series:
    entry = _all(df, spec.get("entry", []))
    exits = spec.get("exit") or []
    if not exits:
        return entry.astype(float)
    ex = _any(df, exits)
    w, inside = [], False
    for e, x in zip(entry.values, ex.values):
        if not inside and e:
            inside = True
        elif inside and x:
            inside = False
        w.append(1.0 if inside else 0.0)
    return pd.Series(w, index=df.index)

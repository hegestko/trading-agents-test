"""Archiv in SQLite (eine Datei: data/agentdesk.db).

Hier landet alles, was man später vergleichen will:
- strategies:  eingebaute und selbst angelegte Strategien
- backtests:   jeder Backtest mit Kennzahlen und Kursverlauf des Depots
- decisions:   jede Agent-Entscheidung mit Begründung und API-Kosten
- fills:       jede ausgeführte Paper-Order
- equity:      Depotwert über die Zeit (für die Live-Ansicht)
- settings:    Einstellungen, die man im Dashboard ändert (z. B. welcher Agent live läuft)
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS strategies (
    name TEXT PRIMARY KEY, title TEXT, paper TEXT, idea TEXT,
    kind TEXT,                -- builtin | rules
    spec TEXT,                -- JSON der Regeln bei kind=rules
    active_since TEXT,        -- Datum, ab dem sie "live" auf Papier mitläuft
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS backtests (
    id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, strategy TEXT, ticker TEXT,
    start TEXT, end TEXT, cost_bps REAL, total_return REAL, cagr REAL, sharpe REAL,
    max_dd REAL, trades INTEGER, exposure REAL, equity TEXT
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, day TEXT, ticker TEXT, action TEXT,
    conviction REAL, reason TEXT, source TEXT, rating TEXT,
    input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL
);
CREATE TABLE IF NOT EXISTS fills (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, day TEXT, ticker TEXT, side TEXT,
    qty REAL, price REAL, reason TEXT, broker TEXT
);
CREATE TABLE IF NOT EXISTS equity (
    ts TEXT, broker TEXT, equity REAL, cash REAL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, data_dir: Path):
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        self.path = Path(data_dir) / "agentdesk.db"
        with self.conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def conn(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")  # Bot und Dashboard lesen und schreiben gleichzeitig
        try:
            yield c
            c.commit()
        finally:
            c.close()

    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        with self.conn() as c:
            return [dict(r) for r in c.execute(sql, params).fetchall()]

    # ---- Einstellungen ------------------------------------------------------
    def get_setting(self, key: str, default: str | None = None) -> str | None:
        rows = self.query("SELECT value FROM settings WHERE key=?", (key,))
        return rows[0]["value"] if rows else default

    def set_setting(self, key: str, value: str) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (key, value))

    # ---- Strategien ---------------------------------------------------------
    def upsert_strategy(self, name: str, title: str, paper: str, idea: str, kind: str,
                        spec: dict | None = None) -> None:
        with self.conn() as c:
            c.execute(
                """INSERT INTO strategies(name,title,paper,idea,kind,spec,created_at) VALUES(?,?,?,?,?,?,?)
                   ON CONFLICT(name) DO UPDATE SET title=excluded.title, paper=excluded.paper,
                   idea=excluded.idea, kind=excluded.kind, spec=excluded.spec""",
                (name, title, paper, idea, kind, json.dumps(spec) if spec else None, now()))

    def set_active(self, name: str, since: str | None) -> None:
        with self.conn() as c:
            c.execute("UPDATE strategies SET active_since=? WHERE name=?", (since, name))

    def strategies(self) -> list[dict]:
        rows = self.query("SELECT * FROM strategies ORDER BY kind, name")
        for r in rows:
            r["spec"] = json.loads(r["spec"]) if r["spec"] else None
        return rows

    def delete_strategy(self, name: str) -> None:
        with self.conn() as c:
            c.execute("DELETE FROM strategies WHERE name=? AND kind='rules'", (name,))

    # ---- Backtests ----------------------------------------------------------
    def add_backtest(self, res, start: str, end: str, cost_bps: float) -> int:
        eq = res.equity.iloc[:: max(1, len(res.equity) // 400)]  # max ~400 Punkte speichern
        with self.conn() as c:
            cur = c.execute(
                """INSERT INTO backtests(created_at,strategy,ticker,start,end,cost_bps,total_return,cagr,
                   sharpe,max_dd,trades,exposure,equity) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (now(), res.name, res.ticker, start, end, cost_bps, res.total_return, res.cagr, res.sharpe,
                 res.max_drawdown, res.trades, res.exposure,
                 json.dumps({str(k.date()): round(float(v), 2) for k, v in eq.items()})))
            return int(cur.lastrowid)

    def latest_backtests(self) -> list[dict]:
        """Pro Strategie und Ticker der jüngste Backtest."""
        return self.query(
            """SELECT * FROM backtests WHERE id IN (SELECT MAX(id) FROM backtests GROUP BY strategy, ticker)
               ORDER BY sharpe DESC""")

    # ---- Live ---------------------------------------------------------------
    def add_decision(self, d, usage: dict | None = None, cost_usd: float = 0.0) -> None:
        usage = usage or {}
        with self.conn() as c:
            c.execute(
                """INSERT INTO decisions(ts,day,ticker,action,conviction,reason,source,rating,input_tokens,
                   output_tokens,cost_usd) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (now(), d.date, d.ticker, d.action.value, d.conviction, d.reason, d.source, d.rating,
                 usage.get("input_tokens", 0), usage.get("output_tokens", 0), cost_usd))

    def add_fill(self, f: dict, broker: str) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO fills(ts,day,ticker,side,qty,price,reason,broker) VALUES(?,?,?,?,?,?,?,?)",
                      (now(), f["day"], f["ticker"], f["side"], f["qty"], f["price"], f.get("reason", ""), broker))

    def add_equity(self, broker: str, equity: float, cash: float) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO equity(ts,broker,equity,cash) VALUES(?,?,?,?)", (now(), broker, equity, cash))

    def api_cost_since(self, since_iso: str) -> float:
        rows = self.query("SELECT COALESCE(SUM(cost_usd),0) AS s FROM decisions WHERE ts>=?", (since_iso,))
        return float(rows[0]["s"])

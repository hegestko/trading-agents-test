"""Lokales Papierdepot: Cash und Positionen in einer JSON-Datei, jede Order im Journal."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from agentdesk.risk import Order


class LocalPaperBroker:
    name = "local"

    def __init__(self, data_dir: Path, starting_cash: float = 100_000.0):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.ledger_path = self.dir / "paper_ledger.json"
        self.journal_path = self.dir / "journal.csv"
        if self.ledger_path.exists():
            self.state = json.loads(self.ledger_path.read_text())
        else:
            self.state = {"cash": starting_cash, "start_cash": starting_cash, "positions": {}, "trades_by_day": {}}
            self._save()

    def _save(self) -> None:
        self.ledger_path.write_text(json.dumps(self.state, indent=2))

    def cash(self) -> float:
        return float(self.state["cash"])

    def positions(self) -> dict[str, dict]:
        return {t: dict(p) for t, p in self.state["positions"].items() if p["qty"] > 0}

    def trades_today(self, day: str) -> int:
        return int(self.state["trades_by_day"].get(day, 0))

    def submit(self, order: Order, price: float, day: str) -> dict:
        pos = self.state["positions"].setdefault(order.ticker, {"qty": 0, "avg_cost": 0.0})
        if order.side == "buy":
            cost = order.qty * price
            if cost > self.state["cash"] + 1e-6:
                raise ValueError("Nicht genug Papier-Cash")
            new_qty = pos["qty"] + order.qty
            pos["avg_cost"] = (pos["qty"] * pos["avg_cost"] + cost) / new_qty
            pos["qty"] = new_qty
            self.state["cash"] -= cost
        else:
            qty = min(order.qty, pos["qty"])  # nie mehr verkaufen als da ist
            self.state["cash"] += qty * price
            pos["qty"] -= qty
            if pos["qty"] == 0:
                pos["avg_cost"] = 0.0
        self.state["trades_by_day"][day] = self.trades_today(day) + 1
        self._save()
        fill = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "day": day,
                "ticker": order.ticker, "side": order.side, "qty": order.qty, "price": round(price, 4),
                "reason": order.reason}
        new = not self.journal_path.exists()
        with self.journal_path.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(fill))
            if new:
                w.writeheader()
            w.writerow(fill)
        return fill

    def equity(self, prices: dict[str, float]) -> float:
        return self.cash() + sum(p["qty"] * prices.get(t, p["avg_cost"]) for t, p in self.positions().items())

    def start_cash(self) -> float:
        return float(self.state.get("start_cash", self.state["cash"]))

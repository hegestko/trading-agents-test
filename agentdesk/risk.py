"""Risikoschicht: macht aus Entscheidungen konkrete Paper-Orders.

Der Agent sagt nur BUY/HOLD/SELL. Wie viel gekauft wird, entscheidet diese Schicht
nach festen Regeln. So kann ein übermütiger Agent nie alles auf eine Karte setzen.

Regeln:
- Nur long. SELL verkauft höchstens, was da ist. Leerverkauf gibt es nicht.
- Positionsgröße bei BUY: Depotwert x MAX_POSITION_PCT x Überzeugung.
- Stop-Loss: fällt der Kurs um STOP_LOSS_PCT unter den Einstiegspreis, wird verkauft,
  egal was der Agent sagt.
- Höchstens MAX_TRADES_PER_DAY Orders pro Tag.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from agentdesk.config import ALLOW_SHORT, Settings
from agentdesk.signals import Action, Decision


@dataclass
class Order:
    ticker: str
    side: str  # "buy" oder "sell"
    qty: int
    reason: str

    def short(self) -> str:
        return f"{self.side.upper()} {self.qty} {self.ticker} ({self.reason})"


def plan_orders(decisions: list[Decision], positions: dict[str, dict], cash: float,
                prices: dict[str, float], settings: Settings, trades_today: int = 0) -> list[Order]:
    assert not ALLOW_SHORT
    equity = cash + sum(p["qty"] * prices.get(t, p.get("avg_cost", 0.0)) for t, p in positions.items())
    budget = settings.max_trades_per_day - trades_today
    orders: list[Order] = []

    # 1) Stop-Loss zuerst, unabhängig vom Agenten
    for t, p in positions.items():
        px = prices.get(t)
        if px and p["qty"] > 0 and px <= p["avg_cost"] * (1 - settings.stop_loss_pct):
            orders.append(Order(t, "sell", int(p["qty"]), f"Stop-Loss {settings.stop_loss_pct:.0%}"))
    stopped = {o.ticker for o in orders}

    # 2) Verkäufe vor Käufen, damit Cash frei wird
    for d in sorted(decisions, key=lambda d: d.action != Action.SELL):
        if d.ticker in stopped or d.ticker not in prices:
            continue
        held = int(positions.get(d.ticker, {}).get("qty", 0))
        px = prices[d.ticker]
        if d.action == Action.SELL and held > 0:
            qty = held if d.conviction >= 0.99 else max(1, math.floor(held * d.conviction))
            orders.append(Order(d.ticker, "sell", min(qty, held), d.reason[:80]))
            cash += min(qty, held) * px
        elif d.action == Action.BUY and d.conviction > 0:
            target_value = equity * settings.max_position_pct * d.conviction
            missing = target_value - held * px
            qty = math.floor(min(missing, cash) / px)
            if qty >= 1:
                orders.append(Order(d.ticker, "buy", qty, d.reason[:80]))
                cash -= qty * px

    if budget <= 0:
        return [o for o in orders if o.ticker in stopped]  # Stop-Loss geht immer durch
    keep = [o for o in orders if o.ticker in stopped]
    rest = [o for o in orders if o.ticker not in stopped][:budget]
    return keep + rest

"""Eine Handelsrunde: für jeden Ticker der Watchlist entscheidet der Agent,
die Risikoschicht plant Orders, der Paper-Broker führt sie aus.

Mit execute=False ist es eine Trockenübung: nur Entscheidungen und geplante Orders.
"""

from __future__ import annotations

import json
from datetime import date

from agentdesk import data
from agentdesk.config import Settings
from agentdesk.risk import plan_orders


def run_cycle(settings: Settings, agent, broker, tickers: list[str] | None = None,
              execute: bool = True, as_of: str | None = None, store=None) -> dict:
    day = as_of or date.today().isoformat()
    tickers = tickers or settings.watchlist
    positions = broker.positions()
    prices = {t: data.latest_price(t) for t in set(tickers) | set(positions)}
    decisions, errors = [], []
    for t in tickers:
        try:
            d = agent.decide(t, day, positions.get(t, {}).get("qty", 0.0))
            decisions.append(d)
            if store is not None:
                usage = dict(getattr(agent, "last_usage", {}) or {})
                store.add_decision(d, usage, float(usage.get("cost_usd", 0.0)))
        except Exception as exc:  # ein Ticker darf die Runde nicht abbrechen
            errors.append(f"{t}: {exc}")
    orders = plan_orders(decisions, positions, broker.cash(), prices, settings, broker.trades_today(day))
    fills = []
    if execute:
        for o in orders:
            try:
                f = broker.submit(o, prices[o.ticker], day)
                fills.append(f)
                if store is not None:
                    store.add_fill(f, broker.name)
            except Exception as exc:
                errors.append(f"{o.ticker}: {exc}")

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with (settings.data_dir / "decisions.jsonl").open("a") as f:
        for d in decisions:
            f.write(json.dumps(d.to_dict(), ensure_ascii=False) + "\n")
    equity = broker.equity(prices)
    if store is not None and execute:
        store.add_equity(broker.name, equity, broker.cash())
    return {"day": day, "decisions": decisions, "orders": orders, "fills": fills, "errors": errors,
            "equity": equity, "executed": execute}


def format_cycle(r: dict) -> str:
    lines = [f"Runde {r['day']} ({'ausgeführt' if r['executed'] else 'nur Vorschau'})"]
    for d in r["decisions"]:
        lines.append("- " + d.short())
    if r["orders"]:
        lines.append("Orders:")
        lines += ["- " + o.short() for o in r["orders"]]
    else:
        lines.append("Keine Orders.")
    if r["errors"]:
        lines.append("Fehler: " + "; ".join(r["errors"]))
    lines.append(f"Depotwert (Papier): {r['equity']:,.2f} $")
    return "\n".join(lines)


def status(settings: Settings, broker) -> str:
    pos = broker.positions()
    prices = {t: data.latest_price(t) for t in pos}
    eq = broker.equity(prices)
    start = broker.start_cash()
    lines = [f"Papierdepot ({broker.name}): {eq:,.2f} $ ({(eq / start - 1):+.2%} seit Start)",
             f"Cash: {broker.cash():,.2f} $"]
    for t, p in pos.items():
        px = prices[t]
        lines.append(f"- {t}: {p['qty']:g} Stück, Einstand {p['avg_cost']:.2f}, jetzt {px:.2f} ({px / p['avg_cost'] - 1:+.1%})")
    if not pos:
        lines.append("Keine Positionen.")
    return "\n".join(lines)

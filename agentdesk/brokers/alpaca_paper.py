"""Alpaca Paper Trading. Nur das Papierkonto: paper=True ist fest eingebaut.

Konto: kostenlos auf alpaca.markets anlegen, im Dashboard auf "Paper" stellen,
dort API-Key und Secret erzeugen und in die lokale .env eintragen.
"""

from __future__ import annotations

import os

from agentdesk.config import PAPER_ONLY
from agentdesk.risk import Order


class AlpacaPaperBroker:
    name = "alpaca"

    def __init__(self):
        assert PAPER_ONLY
        try:
            from alpaca.trading.client import TradingClient
        except ImportError as exc:
            raise RuntimeError('alpaca-py fehlt. Installieren mit: pip install -e ".[alpaca]"') from exc
        key, secret = os.getenv("ALPACA_API_KEY", ""), os.getenv("ALPACA_SECRET_KEY", "")
        if not key or not secret:
            raise RuntimeError("ALPACA_API_KEY und ALPACA_SECRET_KEY fehlen in der .env")
        self.client = TradingClient(key, secret, paper=True)  # niemals False

    def cash(self) -> float:
        return float(self.client.get_account().cash)

    def positions(self) -> dict[str, dict]:
        out = {}
        for p in self.client.get_all_positions():
            qty = float(p.qty)
            if qty > 0:  # Short-Positionen werden ignoriert, wir legen keine an
                out[p.symbol] = {"qty": qty, "avg_cost": float(p.avg_entry_price)}
        return out

    def trades_today(self, day: str) -> int:
        from alpaca.trading.enums import QueryOrderStatus
        from alpaca.trading.requests import GetOrdersRequest

        orders = self.client.get_orders(GetOrdersRequest(status=QueryOrderStatus.ALL, after=f"{day}T00:00:00Z"))
        return len(orders)

    def submit(self, order: Order, price: float, day: str) -> dict:
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import MarketOrderRequest

        if order.side == "sell":
            held = self.positions().get(order.ticker, {}).get("qty", 0)
            if order.qty > held:
                raise ValueError("Würde short gehen, abgelehnt")
        req = MarketOrderRequest(symbol=order.ticker, qty=order.qty,
                                 side=OrderSide.BUY if order.side == "buy" else OrderSide.SELL,
                                 time_in_force=TimeInForce.DAY)
        o = self.client.submit_order(req)
        return {"day": day, "ticker": order.ticker, "side": order.side, "qty": order.qty,
                "price": round(price, 4), "reason": order.reason, "alpaca_id": str(o.id), "status": str(o.status)}

    def equity(self, prices: dict[str, float]) -> float:
        return float(self.client.get_account().equity)

    def start_cash(self) -> float:
        return 100_000.0  # Alpaca-Papierkonten starten standardmäßig mit 100k

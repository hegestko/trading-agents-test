"""Mock-Agent: keine KI, einfache Trendregel. Nur damit die Kette ohne Kosten läuft."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd

from agentdesk import data
from agentdesk.indicators import snapshot
from agentdesk.signals import Action, Decision


class MockAgent:
    name = "mock"

    def decide(self, ticker: str, as_of: str, position_qty: float = 0.0) -> Decision:
        start = (pd.Timestamp(as_of) - timedelta(days=420)).date().isoformat()
        df = data.history(ticker, start, as_of)
        s = snapshot(df)
        above = s["sma50"] is not None and s["close"] > s["sma50"]
        if above and (s["rsi14"] or 50) < 70:
            return Decision(ticker, as_of, Action.BUY, 0.5, "Kurs über 50-Tage-Schnitt, RSI nicht überhitzt", self.name)
        if not above:
            return Decision(ticker, as_of, Action.SELL, 1.0, "Kurs unter 50-Tage-Schnitt", self.name)
        return Decision(ticker, as_of, Action.HOLD, 0.0, "überhitzt, abwarten", self.name)

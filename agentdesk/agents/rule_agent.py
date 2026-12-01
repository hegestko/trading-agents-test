"""Eine regelbasierte Strategie als "Agent": heute investiert -> BUY, sonst SELL."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd

from agentdesk import data
from agentdesk.signals import Action, Decision
from agentdesk.strategies import all_strategies


class RuleAgent:
    def __init__(self, strategy: str, store=None):
        strategies = all_strategies(store)
        if strategy not in strategies:
            raise ValueError(f"Strategie {strategy} gibt es nicht")
        self.strategy = strategies[strategy]
        self.name = f"rule:{strategy}"
        self.last_usage = {}

    def decide(self, ticker: str, as_of: str, position_qty: float = 0.0) -> Decision:
        start = (pd.Timestamp(as_of) - timedelta(days=600)).date().isoformat()
        df = data.history(ticker, start, as_of)
        w = float(self.strategy.weights(df).iloc[-1])
        if w > 0:
            return Decision(ticker, as_of, Action.BUY, min(w, 1.0), f"{self.strategy.title}: Signal investiert", self.name)
        return Decision(ticker, as_of, Action.SELL, 1.0, f"{self.strategy.title}: Signal Cash", self.name)

"""Was ein Agent zurückgibt: eine Entscheidung pro Ticker und Tag."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum


class Action(str, Enum):
    BUY = "BUY"    # kaufen oder aufstocken
    HOLD = "HOLD"  # nichts tun
    SELL = "SELL"  # bestehende Position verkaufen (nie leerverkaufen)


@dataclass
class Decision:
    ticker: str
    date: str
    action: Action
    conviction: float  # 0..1, wie überzeugt; steuert die Positionsgröße bei BUY
    reason: str
    source: str  # welcher Agent
    rating: str = ""  # Original-Rating, z. B. "Overweight" bei TradingAgents

    def to_dict(self) -> dict:
        d = asdict(self)
        d["action"] = self.action.value
        return d

    def short(self) -> str:
        return f"{self.ticker} {self.date}: {self.action.value} ({self.conviction:.0%}) [{self.source}] {self.reason}"


# TradingAgents nutzt eine 5-Stufen-Skala. Abbildung auf long-only:
RATING_TO_ACTION: dict[str, tuple[Action, float]] = {
    "buy": (Action.BUY, 1.0),
    "overweight": (Action.BUY, 0.5),
    "hold": (Action.HOLD, 0.0),
    "underweight": (Action.SELL, 0.5),
    "sell": (Action.SELL, 1.0),
}


def from_rating(ticker: str, date: str, rating: str, reason: str, source: str) -> Decision:
    action, conviction = RATING_TO_ACTION.get(rating.strip().lower(), (Action.HOLD, 0.0))
    return Decision(ticker, date, action, conviction, reason, source, rating=rating)

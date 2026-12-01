"""Einstellungen aus der Umgebung (.env).

Zwei Dinge sind bewusst NICHT einstellbar:
- Echtgeld: es gibt keinen Code-Pfad zu einem Live-Konto.
- Short: der Agent kann nur kaufen oder eine bestehende Position verkaufen.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Feste Sicherheitsregeln (absichtlich Konstanten, keine Einstellungen)
PAPER_ONLY = True
ALLOW_SHORT = False


def _list(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [x.strip().upper() for x in raw.split(",") if x.strip()]


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw not in (None, "") else default


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw not in (None, "") else default


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw in (None, ""):
        return default
    return raw.strip().lower() in ("1", "true", "yes", "ja", "on")


@dataclass
class Settings:
    agent: str = "mock"
    broker: str = "local"
    claude_model: str = "claude-sonnet-5-5"
    watchlist: list[str] = field(default_factory=lambda: ["SPY", "QQQ", "AAPL", "MSFT", "NVDA"])
    starting_cash: float = 100_000.0
    max_position_pct: float = 0.15
    stop_loss_pct: float = 0.08
    max_trades_per_day: int = 5
    run_time_et: str = "15:30"
    auto_trade: bool = False
    data_dir: Path = Path("data")
    telegram_token: str = ""
    telegram_chat_ids: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            agent=os.getenv("AGENT", "mock").strip().lower(),
            broker=os.getenv("BROKER", "local").strip().lower(),
            claude_model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5").strip(),
            watchlist=_list("WATCHLIST", "SPY,QQQ,AAPL,MSFT,NVDA"),
            starting_cash=_float("STARTING_CASH", 100_000.0),
            max_position_pct=_float("MAX_POSITION_PCT", 0.15),
            stop_loss_pct=_float("STOP_LOSS_PCT", 0.08),
            max_trades_per_day=_int("MAX_TRADES_PER_DAY", 5),
            run_time_et=os.getenv("RUN_TIME_ET", "15:30").strip(),
            auto_trade=_bool("AUTO_TRADE", False),
            data_dir=Path(os.getenv("DATA_DIR", "data")),
            telegram_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_ids=[x.strip() for x in os.getenv("TELEGRAM_CHAT_IDS", "").split(",") if x.strip()],
        )

"""Offline-Tests: synthetische Kurse, Mock-Agent, lokales Papierdepot. Kostet nichts."""

import os

os.environ["OFFLINE"] = "1"

import pandas as pd  # noqa: E402

from agentdesk import backtest, data, pipeline  # noqa: E402
from agentdesk.agents.mock import MockAgent  # noqa: E402
from agentdesk.brokers.local_paper import LocalPaperBroker  # noqa: E402
from agentdesk.config import ALLOW_SHORT, PAPER_ONLY, Settings  # noqa: E402
from agentdesk.live import run_cycle  # noqa: E402
from agentdesk.risk import plan_orders  # noqa: E402
from agentdesk.signals import Action, Decision, from_rating  # noqa: E402
from agentdesk.strategies import STRATEGIES  # noqa: E402


def test_safety_constants():
    assert PAPER_ONLY is True
    assert ALLOW_SHORT is False


def test_rating_mapping():
    assert from_rating("X", "2026-01-02", "Overweight", "", "t").action == Action.BUY
    assert from_rating("X", "2026-01-02", "Sell", "", "t").conviction == 1.0
    assert from_rating("X", "2026-01-02", "REVIEW", "", "t").action == Action.HOLD


def test_backtest_never_short_or_levered():
    df = data.synthetic_history("SPY", "2018-01-01", "2024-12-31")
    res = backtest.run(df, pd.Series(5.0, index=df.index), "x", "SPY")
    assert res.weights.max() == 1.0
    res = backtest.run(df, pd.Series(-1.0, index=df.index), "x", "SPY")
    assert res.weights.min() == 0.0 and res.total_return == 0.0


def test_all_strategies_run():
    results, now = pipeline.run_strategies(["SPY", "NVDA"], "2015-01-01", "2024-12-31")
    assert len(results) == 2 * len(STRATEGIES)
    board = backtest.leaderboard(results)
    assert set(["strategie", "sharpe", "cagr"]).issubset(board.columns)
    assert len(now) == len(results)


def test_risk_long_only_and_sizing():
    s = Settings(max_position_pct=0.1)
    decisions = [Decision("AAA", "d", Action.SELL, 1.0, "", "t"),  # nichts im Depot: kein Short
                 Decision("BBB", "d", Action.BUY, 1.0, "", "t")]
    orders = plan_orders(decisions, {}, 10_000, {"AAA": 10, "BBB": 50}, s)
    assert [o.ticker for o in orders] == ["BBB"]
    assert orders[0].qty == 20  # 10% von 10k / 50


def test_stop_loss_overrides_agent():
    s = Settings(stop_loss_pct=0.08)
    pos = {"AAA": {"qty": 10, "avg_cost": 100.0}}
    orders = plan_orders([Decision("AAA", "d", Action.BUY, 1.0, "", "t")], pos, 0, {"AAA": 90.0}, s)
    assert orders[0].side == "sell" and orders[0].qty == 10


def test_cycle_with_mock_agent(tmp_path):
    s = Settings(data_dir=tmp_path, watchlist=["SPY", "QQQ", "NVDA"])
    broker = LocalPaperBroker(tmp_path, 100_000)
    r = run_cycle(s, MockAgent(), broker, execute=True)
    assert len(r["decisions"]) == 3
    assert broker.cash() <= 100_000
    assert all(p["qty"] >= 0 for p in broker.positions().values())
    assert (tmp_path / "decisions.jsonl").exists()


def test_agent_backtest_mock():
    res, bench, log = pipeline.agent_backtest(MockAgent(), "SPY", "2023-01-01", "2024-06-30", every_n_days=10, max_calls=12)
    assert len(log) == 12
    assert bench.name == "buy_hold"


def test_telegram_whitelist(tmp_path):
    from agentdesk.bot.telegram import Bot

    s = Settings(data_dir=tmp_path, telegram_token="x", telegram_chat_ids=["42"])
    bot = Bot(s)
    assert "Chat-ID" in bot.handle(7, "/id")
    assert bot.handle(7, "/status") == "Nicht freigeschaltet."
    assert "Befehle" in bot.handle(42, "/hilfe")
    assert "aus" in bot.handle(42, "/pause")

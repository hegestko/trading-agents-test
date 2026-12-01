"""Tests für Archiv, Regel-Strategien und Zeitplan. Offline, kostet nichts."""

import os

os.environ["OFFLINE"] = "1"

from datetime import datetime  # noqa: E402

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

from agentdesk import data, pipeline  # noqa: E402
from agentdesk.agents import make_agent  # noqa: E402
from agentdesk.agents.mock import MockAgent  # noqa: E402
from agentdesk.bot.telegram import ET_TZ, Runner  # noqa: E402
from agentdesk.brokers.local_paper import LocalPaperBroker  # noqa: E402
from agentdesk.config import Settings, cost_usd  # noqa: E402
from agentdesk.live import run_cycle  # noqa: E402
from agentdesk.signals import Action  # noqa: E402
from agentdesk.store import Store  # noqa: E402
from agentdesk.strategies import all_strategies, sync_builtin  # noqa: E402
from agentdesk.strategies.rules import validate, weights_from_spec  # noqa: E402

SPEC = {"entry": [{"left": "close", "op": ">", "right": "sma:200"}, {"left": "rsi:2", "op": "<", "right": "10"}],
        "exit": [{"left": "close", "op": ">", "right": "sma:5"}]}


def test_rule_spec_long_only_and_validated():
    df = data.synthetic_history("SPY", "2015-01-01", "2024-12-31")
    w = weights_from_spec(df, SPEC)
    assert set(w.unique()) <= {0.0, 1.0} and w.sum() > 0
    with pytest.raises(Exception):
        validate({"entry": [{"left": "__import__('os')", "op": ">", "right": "1"}]})
    with pytest.raises(Exception):
        validate({"entry": []})


def test_store_archive_and_rule_strategy(tmp_path):
    store = Store(tmp_path)
    sync_builtin(store)
    store.upsert_strategy("my_rsi", "Test", "eigene Idee", "x", "rules", SPEC)
    assert "my_rsi" in all_strategies(store)
    results, _ = pipeline.run_strategies(["SPY"], "2015-01-01", "2024-12-31", store=store)
    rows = store.latest_backtests()
    assert {r["strategy"] for r in rows} >= {"buy_hold", "my_rsi"}
    assert rows == sorted(rows, key=lambda r: r["sharpe"], reverse=True)
    store.delete_strategy("buy_hold")  # eingebaute lassen sich nicht löschen
    assert "buy_hold" in {s["name"] for s in store.strategies()}


def test_rule_agent_and_cycle_logs(tmp_path):
    s = Settings(data_dir=tmp_path, watchlist=["SPY"])
    store = Store(tmp_path)
    store.upsert_strategy("always_in", "Immer drin", "", "", "rules",
                          {"entry": [{"left": "close", "op": ">", "right": "0"}], "exit": []})
    agent = make_agent("rule:always_in", s, store)
    assert agent.decide("SPY", data.history("SPY", "2024-01-01").index[-1].date().isoformat()).action == Action.BUY
    run_cycle(s, MockAgent(), LocalPaperBroker(tmp_path), ["SPY", "NVDA"], execute=True, store=store)
    assert len(store.query("SELECT * FROM decisions")) == 2
    assert len(store.query("SELECT * FROM equity")) == 1


def test_cost():
    assert cost_usd("claude-haiku-5-5", 1_000_000, 0) == pytest.approx(0.10)
    assert cost_usd("claude-sonnet-5-5", 12_000, 800) == pytest.approx(0.032)


def test_schedule(tmp_path):
    r = Runner(Settings(data_dir=tmp_path, auto_trade=True, schedule="interval", interval_min=30))
    at = lambda h, m, d=1: datetime(2026, 12, d, h, m, tzinfo=ET_TZ)  # 1.12.2026 ist ein Dienstag
    assert r.due(at(10, 0)) and not r.due(at(8, 0)) and not r.due(at(17, 0)) and not r.due(at(10, 0, 5))
    r.store.set_setting("last_run", at(10, 0).isoformat())
    assert not r.due(at(10, 15)) and r.due(at(10, 30))
    r.store.set_setting("schedule", "daily")
    r.store.set_setting("last_run", "")
    assert not r.due(at(15, 0)) and r.due(at(15, 30))
    r.store.set_setting("auto", "0")
    assert not r.due(at(15, 30))

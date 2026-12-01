"""Pipeline: Strategien aus Papers backtesten, vergleichen und zeigen, was gerade läuft.

1. Alle Strategien aus agentdesk/strategies auf jeden Ticker anwenden.
2. Rangliste nach Sharpe-Ratio (Rendite pro Schwankung).
3. "Was läuft gerade": das heutige Signal jeder Strategie und wie sie sich in den
   letzten 3 Monaten geschlagen hat.
4. Optional: einen Agenten (mock, claude, tradingagents) auf dieselbe Art testen.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from agentdesk import backtest, data
from agentdesk.signals import Action
from agentdesk.strategies import all_strategies


def run_strategies(tickers: list[str], start: str, end: str | None = None,
                   names: list[str] | None = None, cost_bps: float = 5.0, store=None):
    """Backtest aller (oder ausgewählter) Strategien. Mit store wird alles archiviert."""
    strategies = all_strategies(store)
    results, now = [], []
    for t in tickers:
        df = data.history(t, start, end)
        for name, s in strategies.items():
            if names and name not in names:
                continue
            w = s.weights(df)
            res = backtest.run(df, w, name, t, cost_bps=cost_bps)
            results.append(res)
            if store is not None:
                store.add_backtest(res, start, str(df.index[-1].date()), cost_bps)
            last3m = res.equity.iloc[-1] / res.equity.iloc[max(0, len(res.equity) - 63)] - 1
            now.append({"strategie": name, "ticker": t, "signal_heute": "investiert" if w.iloc[-1] > 0 else "Cash",
                        "rendite_3m": round(float(last3m) * 100, 1)})
    return results, pd.DataFrame(now)


def agent_backtest(agent, ticker: str, start: str, end: str, every_n_days: int = 5,
                   max_calls: int = 30, cost_bps: float = 5.0, warmup_days: int = 300):
    """Agent alle N Handelstage entscheiden lassen und daraus ein Zielgewicht bauen.

    Achtung bei LLM-Agenten: das Modell kennt aus dem Training oft, wie es weiterging.
    Das Ergebnis ist deshalb zu optimistisch (Look-ahead-Bias). Jeder Aufruf kostet Geld.
    """
    full = data.history(ticker, (pd.Timestamp(start) - timedelta(days=warmup_days)).date().isoformat(), end)
    df = full[full.index >= pd.Timestamp(start)]
    days = list(df.index[::every_n_days])[:max_calls]
    w, current, log = pd.Series(index=df.index, dtype=float), 0.0, []
    for d in days:
        dec = agent.decide(ticker, d.date().isoformat(), current)
        if dec.action == Action.BUY:
            current = max(current, dec.conviction)
        elif dec.action == Action.SELL:
            current = current * (1 - dec.conviction)
        w.loc[d] = current
        log.append(dec)
    res = backtest.run(df, w.ffill().fillna(0.0), f"agent:{agent.name}", ticker, cost_bps=cost_bps)
    bench = backtest.run(df, pd.Series(1.0, index=df.index), "buy_hold", ticker, cost_bps=cost_bps)
    return res, bench, log


def default_start(years: int = 10) -> str:
    return (date.today() - timedelta(days=365 * years)).isoformat()


def report(tickers: list[str], start: str, end: str | None = None, store=None) -> str:
    results, now = run_strategies(tickers, start, end, store=store)
    board = backtest.leaderboard(results)
    lines = [f"# Rangliste ({start} bis {end or 'heute'})", "",
             "Sortiert nach Sharpe-Ratio. Kosten: 5 Basispunkte pro Umschichtung. Nur long.", "",
             backtest.to_markdown(board), "", "## Was läuft gerade", "",
             backtest.to_markdown(now.sort_values("rendite_3m", ascending=False)), "",
             "## Strategien", ""]
    for s in all_strategies(store).values():
        lines.append(f"- **{s.title}** (`{s.name}`): {s.idea} Quelle: {s.paper}.")
    return "\n".join(lines) + "\n"

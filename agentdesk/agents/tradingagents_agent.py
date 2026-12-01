"""Wrapper um TradingAgents (TauricResearch, Python-Version 0.7.x).

Installation:  pip install -e ".[tradingagents]"
Konfiguration: TradingAgents liest seine eigenen TRADINGAGENTS_* Variablen aus .env,
z. B. TRADINGAGENTS_LLM_PROVIDER=anthropic plus ANTHROPIC_API_KEY.

Hinweis: Seit Version 1.0 (Nov 2026) ist TradingAgents auf GitHub ein reines
Research-Werkzeug in TypeScript, das keine Trades vorschlägt. Die Multi-Agenten-
Handelsentscheidung (Buy/Overweight/Hold/Underweight/Sell) gibt es in 0.7.x.
"""

from __future__ import annotations

import os

from agentdesk.signals import Decision, from_rating


class TradingAgentsAgent:
    name = "tradingagents"

    def __init__(self, analysts: tuple[str, ...] | None = None):
        try:
            from tradingagents.default_config import DEFAULT_CONFIG
            from tradingagents.graph.trading_graph import TradingAgentsGraph
        except ImportError as exc:
            raise RuntimeError('TradingAgents fehlt. Installieren mit: pip install -e ".[tradingagents]"') from exc

        config = DEFAULT_CONFIG.copy()
        config["output_language"] = os.getenv("TRADINGAGENTS_OUTPUT_LANGUAGE", "German")
        # Analysten: market, social, news, fundamentals. Weniger = billiger.
        default = os.getenv("TRADINGAGENTS_ANALYSTS", "market,news,fundamentals")
        self.analysts = analysts or tuple(a.strip() for a in default.split(",") if a.strip())
        self.graph = TradingAgentsGraph(list(self.analysts), config=config)

    def decide(self, ticker: str, as_of: str, position_qty: float = 0.0) -> Decision:
        state, rating = self.graph.propagate(ticker, as_of)
        text = str(state.get("final_trade_decision", ""))
        reason = " ".join(text.split())[:300] if text else f"TradingAgents-Rating {rating}"
        return from_rating(ticker, as_of, rating, reason, "tradingagents")

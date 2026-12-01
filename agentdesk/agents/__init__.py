"""Agenten: bekommen Ticker + Datum, liefern eine Decision.

- mock:          ohne KI, feste Regel. Zum Testen der ganzen Kette, kostet nichts.
- claude:        eigener kleiner Agent. Claude ruft selbst Werkzeuge auf
                 (Kurse, Kennzahlen, News, Position) und entscheidet dann.
- rule:NAME:     eine regelbasierte Strategie (eingebaut oder im Dashboard angelegt) live auf Papier.
- tradingagents: das Multi-Agenten-Framework von TauricResearch (Python 0.7.x):
                 Analysten, Bull-vs-Bear-Debatte, Trader, Risiko-Team, Portfolio-Manager.
"""

from __future__ import annotations

from agentdesk.config import Settings


def make_agent(name: str, settings: Settings, store=None):
    name = name.strip()
    if name.lower().startswith("rule:"):
        from agentdesk.agents.rule_agent import RuleAgent

        return RuleAgent(name.split(":", 1)[1], store)
    name = name.lower()
    if name == "mock":
        from agentdesk.agents.mock import MockAgent

        return MockAgent()
    if name == "claude":
        from agentdesk.agents.claude_agent import ClaudeAgent

        return ClaudeAgent(model=settings.claude_model)
    if name == "tradingagents":
        from agentdesk.agents.tradingagents_agent import TradingAgentsAgent

        return TradingAgentsAgent()
    raise ValueError(f"Unbekannter Agent: {name} (mock, claude, tradingagents)")

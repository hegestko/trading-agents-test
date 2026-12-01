"""Eigener kleiner Agent mit Claude: Claude entscheidet selbst, welche Daten es sich holt.

Ablauf (Tool-Use-Schleife):
1. Wir geben Claude den Auftrag ("Entscheide für NVDA zum Datum X") und Werkzeuge.
2. Claude ruft Werkzeuge auf: Kurse, Kennzahlen, News, aktuelle Position.
3. Wir führen die Werkzeuge aus und geben die Ergebnisse zurück.
4. Am Ende ruft Claude `submit_decision` auf. Das ist die Entscheidung.

Wichtig für Backtests: Die Werkzeuge liefern nur Daten bis zum Stichtag. News gibt es
nur für heute (Yahoo liefert keine alten News). Das Modell selbst kennt aber aus dem
Training, wie es weiterging. Backtests mit LLMs sind deshalb zu optimistisch.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd

from agentdesk import data
from agentdesk.config import cost_usd
from agentdesk.indicators import snapshot
from agentdesk.signals import Action, Decision

SYSTEM = """You are a cautious equity analyst running a PAPER-MONEY trading experiment.
For one ticker and one as-of date you decide BUY, HOLD or SELL.
Rules:
- Long only. SELL means: sell an existing position. Never short.
- Use the tools to look at price history, indicators, news (only available for today) and the current position.
- Only use information up to the as-of date. Do not use anything you might know about later events.
- Be honest about uncertainty: when the picture is mixed, HOLD.
- Finish by calling submit_decision exactly once. Write the reason in German, 1 to 3 short sentences, plain language."""

TOOLS = [
    {
        "name": "get_price_history",
        "description": "Daily closing prices up to the as-of date. Returns date and close for the last N trading days.",
        "input_schema": {
            "type": "object",
            "properties": {"days": {"type": "integer", "description": "Number of trading days, 5 to 260"}},
            "required": ["days"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "get_indicators",
        "description": "Technical snapshot at the as-of date: SMA20/50/200, RSI14, 1/3/12-month returns, 20-day volatility, 52-week high/low.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        "strict": True,
    },
    {
        "name": "get_news",
        "description": "Recent news headlines for the ticker. Only available when the as-of date is today.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        "strict": True,
    },
    {
        "name": "get_position",
        "description": "Current paper position in this ticker (shares held).",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        "strict": True,
    },
    {
        "name": "submit_decision",
        "description": "Submit the final decision. Call exactly once, at the end.",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["BUY", "HOLD", "SELL"]},
                "conviction": {"type": "number", "description": "0.0 to 1.0"},
                "reason": {"type": "string", "description": "German, 1 to 3 short sentences"},
            },
            "required": ["action", "conviction", "reason"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]


class ClaudeAgent:
    name = "claude"

    def __init__(self, model: str = "claude-sonnet-5-5", effort: str = "medium", max_turns: int = 8):
        import anthropic

        self.client = anthropic.Anthropic()  # liest ANTHROPIC_API_KEY aus der Umgebung
        self.model = model
        self.effort = effort
        self.max_turns = max_turns
        self.last_usage = {"input_tokens": 0, "output_tokens": 0}

    # ---- Werkzeuge -----------------------------------------------------------
    def _run_tool(self, name: str, args: dict, ticker: str, as_of: str, position_qty: float) -> str:
        start = (pd.Timestamp(as_of) - timedelta(days=420)).date().isoformat()
        if name == "get_price_history":
            days = max(5, min(int(args.get("days", 60)), 260))
            df = data.history(ticker, start, as_of).tail(days)
            return json.dumps([{"date": str(i.date()), "close": round(float(c), 2)} for i, c in df["close"].items()])
        if name == "get_indicators":
            return json.dumps(snapshot(data.history(ticker, start, as_of)))
        if name == "get_news":
            if as_of != date.today().isoformat():
                return "News sind nur für heute verfügbar, nicht für historische Daten."
            return json.dumps(data.news(ticker), ensure_ascii=False)
        if name == "get_position":
            return json.dumps({"ticker": ticker, "shares": position_qty})
        raise ValueError(f"Unbekanntes Werkzeug {name}")

    # ---- Schleife ------------------------------------------------------------
    def decide(self, ticker: str, as_of: str, position_qty: float = 0.0) -> Decision:
        import anthropic

        messages: list = [{
            "role": "user",
            "content": f"Ticker: {ticker}\nAs-of date: {as_of}\nDecide BUY, HOLD or SELL for the paper portfolio.",
        }]
        self.last_usage = {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
        for _ in range(self.max_turns):
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=SYSTEM,
                tools=TOOLS,
                messages=messages,
                output_config={"effort": self.effort},
                # Wenn das Modell eine Anfrage ablehnt, springt automatisch ein anderes Modell ein.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            self.last_usage["input_tokens"] += response.usage.input_tokens
            self.last_usage["output_tokens"] += response.usage.output_tokens
            self.last_usage["cost_usd"] = cost_usd(self.model, self.last_usage["input_tokens"],
                                                   self.last_usage["output_tokens"])

            if response.stop_reason == "refusal":
                return Decision(ticker, as_of, Action.HOLD, 0.0, "Modell hat abgelehnt, daher HOLD", self.name)
            if response.stop_reason == "pause_turn":
                messages.append({"role": "assistant", "content": response.content})
                continue

            tool_uses = [b for b in response.content if b.type == "tool_use"]
            messages.append({"role": "assistant", "content": response.content})
            if not tool_uses:
                messages.append({"role": "user", "content": "Please finish by calling submit_decision."})
                continue

            results = []
            for tu in tool_uses:
                if tu.name == "submit_decision":
                    a = tu.input
                    action = Action(a["action"])
                    conviction = max(0.0, min(float(a.get("conviction", 0.5)), 1.0))
                    return Decision(ticker, as_of, action, conviction, a.get("reason", ""), f"claude:{self.model}")
                try:
                    out = self._run_tool(tu.name, tu.input, ticker, as_of, position_qty)
                    results.append({"type": "tool_result", "tool_use_id": tu.id, "content": out})
                except Exception as exc:  # Fehler zurück an das Modell, nicht abbrechen
                    results.append({"type": "tool_result", "tool_use_id": tu.id, "content": f"Error: {exc}", "is_error": True})
            messages.append({"role": "user", "content": results})

        return Decision(ticker, as_of, Action.HOLD, 0.0, "keine Entscheidung nach max. Runden, daher HOLD", self.name)

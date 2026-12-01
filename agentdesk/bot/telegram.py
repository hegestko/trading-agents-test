"""Telegram-Bot: das Papierdepot per Handy steuern.

Einrichten:
1. In Telegram @BotFather öffnen, /newbot senden, Namen wählen. Du bekommst einen Token.
2. Token in die .env als TELEGRAM_BOT_TOKEN eintragen und `agentdesk bot` starten.
3. Dem Bot /id schreiben. Die Zahl als TELEGRAM_CHAT_IDS in die .env, Bot neu starten.
   Ab dann reagiert der Bot nur noch auf dich.

Der Bot nutzt Long-Polling (fragt Telegram regelmäßig). Dafür braucht der Server
keinen offenen Port und keine Domain.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from agentdesk import live, pipeline
from agentdesk.agents import make_agent
from agentdesk.brokers import make_broker
from agentdesk.config import Settings
from agentdesk.research import papers

log = logging.getLogger("agentdesk.bot")
ET_TZ = ZoneInfo("America/New_York")

HELP = """Befehle (alles nur Papiergeld):
/status  Depot und Positionen
/frage NVDA  Agent fragen, ohne zu handeln
/runde  Vorschau: was der Agent jetzt für die Watchlist tun würde
/handeln  Runde ausführen (Paper-Orders)
/rangliste  Strategien aus Papers im Vergleich
/papers  neue Papers zu LLM-Trading (arXiv)
/watchlist  zeigen, oder setzen: /watchlist SPY,AAPL
/pause  automatische Runde aus
/weiter  automatische Runde an
/id  deine Chat-ID"""


class Bot:
    def __init__(self, settings: Settings):
        if not settings.telegram_token:
            raise RuntimeError("TELEGRAM_BOT_TOKEN fehlt in der .env")
        self.s = settings
        self.api = f"https://api.telegram.org/bot{settings.telegram_token}"
        self.state_path = settings.data_dir / "bot_state.json"
        self.state = {"offset": 0, "auto": settings.auto_trade, "last_auto_day": "", "watchlist": settings.watchlist}
        if self.state_path.exists():
            self.state.update(json.loads(self.state_path.read_text()))
        self._agent = None
        self._broker = None

    # ---- Hilfen ---------------------------------------------------------------
    def _save(self):
        self.s.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(self.state, indent=2))

    @property
    def agent(self):
        if self._agent is None:
            self._agent = make_agent(self.s.agent, self.s)
        return self._agent

    @property
    def broker(self):
        if self._broker is None:
            self._broker = make_broker(self.s)
        return self._broker

    def send(self, chat_id, text: str):
        for i in range(0, max(len(text), 1), 3900):  # Telegram-Limit 4096 Zeichen
            requests.post(f"{self.api}/sendMessage", json={"chat_id": chat_id, "text": text[i:i + 3900]}, timeout=30)

    def broadcast(self, text: str):
        for cid in self.s.telegram_chat_ids:
            self.send(cid, text)

    def allowed(self, chat_id) -> bool:
        return str(chat_id) in self.s.telegram_chat_ids

    # ---- Befehle --------------------------------------------------------------
    def handle(self, chat_id, text: str) -> str:
        cmd, _, arg = text.strip().partition(" ")
        cmd = cmd.split("@")[0].lower()
        if cmd == "/id":
            return f"Deine Chat-ID: {chat_id}"
        if cmd == "/start" and not self.allowed(chat_id):
            return f"Hallo. Trag diese Chat-ID als TELEGRAM_CHAT_IDS in die .env ein: {chat_id}"
        if not self.allowed(chat_id):
            return "Nicht freigeschaltet."
        wl = self.state["watchlist"]
        if cmd in ("/start", "/hilfe", "/help"):
            return HELP
        if cmd == "/status":
            return live.status(self.s, self.broker) + f"\nAuto-Runde: {'an' if self.state['auto'] else 'aus'} ({self.s.run_time_et} New York)"
        if cmd == "/frage":
            t = (arg or wl[0]).strip().upper()
            d = self.agent.decide(t, datetime.now(ET_TZ).date().isoformat(), self.broker.positions().get(t, {}).get("qty", 0.0))
            return d.short()
        if cmd in ("/runde", "/handeln"):
            r = live.run_cycle(self.s, self.agent, self.broker, wl, execute=(cmd == "/handeln"))
            return live.format_cycle(r)
        if cmd == "/rangliste":
            results, now = pipeline.run_strategies(wl, pipeline.default_start(10))
            board = pipeline.backtest.leaderboard(results).head(10)
            lines = ["Top 10 (Sharpe, 10 Jahre):"]
            lines += [f"{r.strategie} {r.ticker}: Sharpe {r.sharpe}, CAGR {r.cagr}%, MaxDD {r.max_dd}%" for r in board.itertuples()]
            return "\n".join(lines)
        if cmd == "/papers":
            ps = papers.fetch("llm", 8)
            papers.save(ps, self.s.data_dir / "papers.json")
            return papers.format_list(ps)
        if cmd == "/watchlist":
            if arg:
                self.state["watchlist"] = [x.strip().upper() for x in arg.replace(" ", ",").split(",") if x.strip()][:15]
                self._save()
            return "Watchlist: " + ", ".join(self.state["watchlist"])
        if cmd == "/pause":
            self.state["auto"] = False
            self._save()
            return "Automatische Runde ist aus."
        if cmd == "/weiter":
            self.state["auto"] = True
            self._save()
            return f"Automatische Runde ist an: Mo bis Fr um {self.s.run_time_et} (New York)."
        return "Unbekannter Befehl. /hilfe zeigt alle."

    # ---- Zeitplan -------------------------------------------------------------
    def maybe_auto(self):
        now = datetime.now(ET_TZ)
        day = now.date().isoformat()
        if not self.state["auto"] or now.weekday() >= 5 or self.state["last_auto_day"] == day:
            return
        if now.strftime("%H:%M") < self.s.run_time_et:
            return
        self.state["last_auto_day"] = day
        self._save()
        try:
            r = live.run_cycle(self.s, self.agent, self.broker, self.state["watchlist"], execute=True)
            self.broadcast(live.format_cycle(r))
        except Exception as exc:
            self.broadcast(f"Auto-Runde fehlgeschlagen: {exc}")

    # ---- Hauptschleife --------------------------------------------------------
    def run_forever(self):
        log.info("Bot läuft. Agent=%s Broker=%s", self.s.agent, self.s.broker)
        while True:
            try:
                r = requests.get(f"{self.api}/getUpdates",
                                 params={"offset": self.state["offset"], "timeout": 50}, timeout=60)
                for u in r.json().get("result", []):
                    self.state["offset"] = u["update_id"] + 1
                    msg = u.get("message") or {}
                    if "text" in msg:
                        cid = msg["chat"]["id"]
                        try:
                            reply = self.handle(cid, msg["text"])
                        except Exception as exc:
                            reply = f"Fehler: {exc}"
                        self.send(cid, reply)
                self._save()
                self.maybe_auto()
            except requests.RequestException as exc:
                log.warning("Telegram nicht erreichbar: %s", exc)
                time.sleep(10)

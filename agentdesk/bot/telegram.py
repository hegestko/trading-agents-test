"""Dauerläufer auf dem Server: Zeitplan für Paper-Runden plus (optional) Telegram.

Zeitplan (Einstellung im Dashboard oder in der .env):
- daily:    einmal pro Handelstag um RUN_TIME_ET (New Yorker Zeit)
- interval: alle INTERVAL_MIN Minuten während der Börsenzeit (9:30 bis 16:00 New York, Mo bis Fr)
Feiertage werden nicht erkannt. An Feiertagen bekommt der Agent einfach die Kurse vom Vortag.

Telegram einrichten:
1. In Telegram @BotFather öffnen, /newbot senden, Namen wählen. Du bekommst einen Token.
2. Token in die .env als TELEGRAM_BOT_TOKEN eintragen und den Dienst starten.
3. Dem Bot /id schreiben. Die Zahl als TELEGRAM_CHAT_IDS in die .env, Dienst neu starten.
   Ab dann reagiert der Bot nur noch auf dich.
Der Bot fragt Telegram regelmäßig ab (Long-Polling). Dafür braucht der Server keinen offenen Port.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from agentdesk import live, pipeline
from agentdesk.agents import make_agent
from agentdesk.brokers import make_broker
from agentdesk.config import Settings
from agentdesk.research import papers
from agentdesk.store import Store
from agentdesk.strategies import sync_builtin

log = logging.getLogger("agentdesk.bot")
ET_TZ = ZoneInfo("America/New_York")
MARKET_OPEN, MARKET_CLOSE = "09:30", "16:00"

HELP = """Befehle (alles nur Papiergeld):
/status  Depot und Positionen
/frage NVDA  Agent fragen, ohne zu handeln
/runde  Vorschau: was der Agent jetzt für die Watchlist tun würde
/handeln  Runde ausführen (Paper-Orders)
/rangliste  Strategien im Vergleich
/papers  neue Papers zu LLM-Trading (arXiv)
/watchlist  zeigen, oder setzen: /watchlist SPY,AAPL
/agent  zeigen, oder setzen: /agent claude, /agent mock, /agent rule:faber_trend
/pause  automatische Runden aus
/weiter  automatische Runden an
/id  deine Chat-ID"""


class Runner:
    def __init__(self, settings: Settings, store: Store | None = None):
        self.s = settings
        self.store = store or Store(settings.data_dir)
        sync_builtin(self.store)
        # Startwerte aus der .env, danach gelten die Werte aus dem Dashboard / Telegram
        defaults = {"auto": "1" if settings.auto_trade else "0", "watchlist": ",".join(settings.watchlist),
                    "live_agent": settings.agent, "schedule": settings.schedule,
                    "interval_min": str(settings.interval_min), "last_run": ""}
        for k, v in defaults.items():
            if self.store.get_setting(k) is None:
                self.store.set_setting(k, v)
        self.api = f"https://api.telegram.org/bot{settings.telegram_token}" if settings.telegram_token else None
        self.offset_path = settings.data_dir / "telegram_offset.json"
        self.offset = json.loads(self.offset_path.read_text())["offset"] if self.offset_path.exists() else 0
        self._agent, self._agent_name, self._broker = None, None, None

    # ---- Einstellungen ------------------------------------------------------
    def setting(self, key: str) -> str:
        return self.store.get_setting(key) or ""

    @property
    def watchlist(self) -> list[str]:
        return [t for t in self.setting("watchlist").split(",") if t]

    @property
    def agent(self):
        name = self.setting("live_agent") or self.s.agent
        if self._agent is None or self._agent_name != name:
            self._agent, self._agent_name = make_agent(name, self.s, self.store), name
        return self._agent

    @property
    def broker(self):
        if self._broker is None:
            self._broker = make_broker(self.s)
        return self._broker

    # ---- Telegram -----------------------------------------------------------
    def send(self, chat_id, text: str):
        if not self.api:
            return
        for i in range(0, max(len(text), 1), 3900):  # Telegram-Limit 4096 Zeichen
            requests.post(f"{self.api}/sendMessage", json={"chat_id": chat_id, "text": text[i:i + 3900]}, timeout=30)

    def broadcast(self, text: str):
        for cid in self.s.telegram_chat_ids:
            self.send(cid, text)

    def allowed(self, chat_id) -> bool:
        return str(chat_id) in self.s.telegram_chat_ids

    def handle(self, chat_id, text: str) -> str:
        cmd, _, arg = text.strip().partition(" ")
        cmd = cmd.split("@")[0].lower()
        if cmd == "/id":
            return f"Deine Chat-ID: {chat_id}"
        if cmd == "/start" and not self.allowed(chat_id):
            return f"Hallo. Trag diese Chat-ID als TELEGRAM_CHAT_IDS in die .env ein: {chat_id}"
        if not self.allowed(chat_id):
            return "Nicht freigeschaltet."
        if cmd in ("/start", "/hilfe", "/help"):
            return HELP
        if cmd == "/status":
            sched = self.setting("schedule")
            when = f"alle {self.setting('interval_min')} Min." if sched == "interval" else f"täglich {self.s.run_time_et}"
            return (live.status(self.s, self.broker) + f"\nAgent: {self.setting('live_agent')}"
                    + f"\nAuto-Runden: {'an' if self.setting('auto') == '1' else 'aus'} ({when}, New York)")
        if cmd == "/frage":
            t = (arg or self.watchlist[0]).strip().upper()
            d = self.agent.decide(t, datetime.now(ET_TZ).date().isoformat(),
                                  self.broker.positions().get(t, {}).get("qty", 0.0))
            return d.short()
        if cmd in ("/runde", "/handeln"):
            r = live.run_cycle(self.s, self.agent, self.broker, self.watchlist,
                               execute=(cmd == "/handeln"), store=self.store)
            return live.format_cycle(r)
        if cmd == "/rangliste":
            board = [b for b in self.store.latest_backtests() if b["ticker"] in self.watchlist][:10]
            if not board:
                return "Noch keine Backtests im Archiv. Im Dashboard oder mit `agentdesk leaderboard` starten."
            return "Top 10 (Sharpe):\n" + "\n".join(
                f"{b['strategy']} {b['ticker']}: Sharpe {b['sharpe']:.2f}, CAGR {b['cagr']:.1%}, MaxDD {b['max_dd']:.1%}"
                for b in board)
        if cmd == "/papers":
            ps = papers.fetch("llm", 8)
            papers.save(ps, self.s.data_dir / "papers.json")
            return papers.format_list(ps)
        if cmd == "/watchlist":
            if arg:
                wl = [x.strip().upper() for x in arg.replace(" ", ",").split(",") if x.strip()][:15]
                self.store.set_setting("watchlist", ",".join(wl))
            return "Watchlist: " + ", ".join(self.watchlist)
        if cmd == "/agent":
            if arg:
                make_agent(arg.strip(), self.s, self.store)  # prüft, ob es ihn gibt
                self.store.set_setting("live_agent", arg.strip())
            return f"Live-Agent: {self.setting('live_agent')}"
        if cmd == "/pause":
            self.store.set_setting("auto", "0")
            return "Automatische Runden sind aus."
        if cmd == "/weiter":
            self.store.set_setting("auto", "1")
            return "Automatische Runden sind an."
        return "Unbekannter Befehl. /hilfe zeigt alle."

    # ---- Zeitplan -------------------------------------------------------------
    def due(self, now: datetime) -> bool:
        if self.setting("auto") != "1" or now.weekday() >= 5:
            return False
        hm = now.strftime("%H:%M")
        last = self.setting("last_run")
        if self.setting("schedule") == "interval":
            if not (MARKET_OPEN <= hm <= MARKET_CLOSE):
                return False
            minutes = max(5, int(self.setting("interval_min") or 30))
            return not last or now - datetime.fromisoformat(last) >= timedelta(minutes=minutes)
        return hm >= self.s.run_time_et and not last.startswith(now.date().isoformat())

    def maybe_auto(self):
        now = datetime.now(ET_TZ).replace(second=0, microsecond=0)
        if not self.due(now):
            return
        self.store.set_setting("last_run", now.isoformat())
        try:
            r = live.run_cycle(self.s, self.agent, self.broker, self.watchlist, execute=True, store=self.store)
            if r["orders"] or r["errors"]:
                self.broadcast(live.format_cycle(r))  # nur melden, wenn etwas passiert ist
        except Exception as exc:
            log.exception("Auto-Runde fehlgeschlagen")
            self.broadcast(f"Auto-Runde fehlgeschlagen: {exc}")

    def weekly_leaderboard(self):
        """Einmal pro Woche (Samstag) alle Strategien neu backtesten und archivieren."""
        now = datetime.now(ET_TZ)
        week = now.strftime("%G-W%V")
        if now.weekday() != 5 or self.setting("last_leaderboard") == week:
            return
        self.store.set_setting("last_leaderboard", week)
        try:
            pipeline.run_strategies(self.watchlist, pipeline.default_start(10), store=self.store)
        except Exception:
            log.exception("Wöchentlicher Backtest fehlgeschlagen")

    # ---- Hauptschleife ------------------------------------------------------
    def poll_telegram(self):
        r = requests.get(f"{self.api}/getUpdates", params={"offset": self.offset, "timeout": 25}, timeout=35)
        for u in r.json().get("result", []):
            self.offset = u["update_id"] + 1
            msg = u.get("message") or {}
            if "text" in msg:
                cid = msg["chat"]["id"]
                try:
                    reply = self.handle(cid, msg["text"])
                except Exception as exc:
                    reply = f"Fehler: {exc}"
                self.send(cid, reply)
        self.offset_path.write_text(json.dumps({"offset": self.offset}))

    def run_forever(self):
        log.info("Läuft. Telegram %s", "an" if self.api else "aus (kein Token)")
        while True:
            try:
                if self.api:
                    self.poll_telegram()
                else:
                    time.sleep(30)
                self.maybe_auto()
                self.weekly_leaderboard()
            except requests.RequestException as exc:
                log.warning("Netzwerkfehler: %s", exc)
                time.sleep(10)
            except Exception:
                log.exception("Unerwarteter Fehler")
                time.sleep(30)


Bot = Runner  # alter Name

"""Kommandozeile: `agentdesk <befehl>` oder `python -m agentdesk <befehl>`."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agentdesk", description="Agentic Paper Trading (nur Papiergeld).")
    p.add_argument("--offline", action="store_true", help="synthetische Kurse statt Yahoo (zum Testen)")
    p.add_argument("--agent", help="mock, claude oder tradingagents (sonst AGENT aus .env)")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("decide", help="Agent zu einem Ticker fragen, ohne zu handeln")
    d.add_argument("ticker")
    d.add_argument("--date", default=date.today().isoformat())

    c = sub.add_parser("cycle", help="Runde über die Watchlist")
    c.add_argument("--execute", action="store_true", help="Paper-Orders wirklich ausführen")

    sub.add_parser("status", help="Papierdepot anzeigen")

    b = sub.add_parser("leaderboard", help="Strategien aus Papers backtesten und vergleichen")
    b.add_argument("--tickers", help="Komma-Liste, sonst Watchlist")
    b.add_argument("--start", help="Startdatum, Standard: vor 10 Jahren")
    b.add_argument("--out", help="Ergebnis als Markdown speichern")

    a = sub.add_parser("agent-backtest", help="Agent über die Vergangenheit testen (LLM kostet Geld!)")
    a.add_argument("ticker")
    a.add_argument("--start", required=True)
    a.add_argument("--end", default=date.today().isoformat())
    a.add_argument("--every", type=int, default=5, help="alle N Handelstage entscheiden")
    a.add_argument("--max-calls", type=int, default=20, help="Obergrenze an Agent-Aufrufen")

    pa = sub.add_parser("papers", help="neue Papers von arXiv")
    pa.add_argument("--topic", default="llm", help="llm, momentum, all oder eigene arXiv-Suche")

    sub.add_parser("run", help="Dauerläufer: Zeitplan für Paper-Runden plus Telegram (falls Token gesetzt)")
    sub.add_parser("bot", help="wie run (alter Name)")
    sub.add_parser("dashboard", help="Web-Dashboard starten (http://localhost:8501)")

    args = p.parse_args(argv)
    if args.offline:
        os.environ["OFFLINE"] = "1"

    from agentdesk.config import Settings

    s = Settings.from_env()
    if args.agent:
        s.agent = args.agent.lower()

    if args.cmd == "decide":
        from agentdesk.agents import make_agent

        print(make_agent(s.agent, s).decide(args.ticker.upper(), args.date).short())
    elif args.cmd == "cycle":
        from agentdesk import live
        from agentdesk.agents import make_agent
        from agentdesk.brokers import make_broker

        from agentdesk.store import Store

        store = Store(s.data_dir)
        r = live.run_cycle(s, make_agent(s.agent, s, store), make_broker(s), execute=args.execute, store=store)
        print(live.format_cycle(r))
    elif args.cmd == "status":
        from agentdesk import live
        from agentdesk.brokers import make_broker

        print(live.status(s, make_broker(s)))
    elif args.cmd == "leaderboard":
        from agentdesk import pipeline

        tickers = [t.strip().upper() for t in args.tickers.split(",")] if args.tickers else s.watchlist
        from agentdesk.store import Store

        md = pipeline.report(tickers, args.start or pipeline.default_start(10), store=Store(s.data_dir))
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(md)
        print(md)
    elif args.cmd == "agent-backtest":
        from agentdesk import backtest, pipeline
        from agentdesk.agents import make_agent

        if s.agent != "mock":
            print(f"Hinweis: bis zu {args.max_calls} Aufrufe an '{s.agent}'. Das kostet API-Guthaben. "
                  "Und das Modell kennt die Vergangenheit, das Ergebnis ist zu optimistisch.", file=sys.stderr)
        agent = make_agent(s.agent, s)
        res, bench, log = pipeline.agent_backtest(agent, args.ticker.upper(), args.start, args.end,
                                                  args.every, args.max_calls)
        for dec in log:
            print(dec.short())
        print()
        print(backtest.to_markdown(backtest.leaderboard([res, bench])))
    elif args.cmd == "papers":
        from agentdesk.research import papers

        try:
            ps = papers.fetch(args.topic)
        except Exception as exc:
            print(f"arXiv nicht erreichbar: {exc.__class__.__name__}", file=sys.stderr)
            return 1
        papers.save(ps, s.data_dir / "papers.json")
        print(papers.format_list(ps, 15))
    elif args.cmd in ("run", "bot"):
        import logging

        from agentdesk.bot.telegram import Runner

        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        Runner(s).run_forever()
    elif args.cmd == "dashboard":
        import subprocess

        app = Path(__file__).parent / "dashboard" / "app.py"
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app),
                                "--server.address", os.getenv("DASHBOARD_ADDRESS", "127.0.0.1"),
                                "--server.port", "8501", "--browser.gatherUsageStats", "false"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

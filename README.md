# trading-agents-test

Ein Spielplatz für **agentic Trading mit Papiergeld**. Ein KI-Agent schaut sich Kurse,
Kennzahlen und News an und entscheidet KAUFEN, HALTEN oder VERKAUFEN. Eine feste
Risikoschicht macht daraus kleine Orders in einem **Papierdepot**. Gesteuert wird das
Ganze per Kommandozeile oder per Telegram vom Handy.

Dazu gibt es eine **Pipeline**: Strategien aus bekannten Papers werden über 10 Jahre
getestet, in einer Rangliste verglichen, und du siehst, welche gerade investiert ist.

## Sicherheitsregeln (fest im Code)

- **Nur Papiergeld.** Es gibt keinen Code-Pfad zu einem Echtgeld-Konto. Alpaca läuft fest mit `paper=True`.
- **Nur long.** Der Agent kann kaufen oder Bestehendes verkaufen. Leerverkauf (short) gibt es nicht.
- **Risikoschicht schlägt Agent.** Max. 15 % des Depots pro Aktie, Stop-Loss bei minus 8 %, max. 5 Orders pro Tag. Alles in der `.env` einstellbar.
- **Schlüssel bleiben bei dir.** API-Keys stehen nur in deiner lokalen `.env`, die nie ins Repo kommt.

## Was ist hier "agentic"?

| | Regelbasiert (Strategien) | Agentic (Claude, TradingAgents) |
|---|---|---|
| Wer entscheidet | eine feste Formel, z. B. "Kurs über 200-Tage-Schnitt" | ein Sprachmodell, das selbst Daten holt und abwägt |
| Infos | nur Kurse | Kurse, Kennzahlen, News, Fundamentaldaten |
| Kosten | gratis | jede Entscheidung kostet API-Guthaben |
| Backtest | ehrlich | zu optimistisch, weil das Modell die Vergangenheit kennt |

Drei Agenten sind eingebaut:

- **mock**: keine KI, einfache Trendregel. Zum Ausprobieren, kostet nichts.
- **claude**: ein kleiner eigener Agent. Claude ruft Werkzeuge auf (Kursverlauf, Kennzahlen, News, Position) und gibt am Ende eine Entscheidung mit Begründung auf Deutsch ab. Code: `agentdesk/agents/claude_agent.py`.
- **tradingagents**: das bekannte Multi-Agenten-Framework von TauricResearch. Mehrere Analysten, eine Bull-gegen-Bear-Debatte, ein Trader, ein Risiko-Team und ein Portfolio-Manager. Eingebunden ist die Python-Version v0.7.1 (die neue Version 1.x ist nur noch ein Recherche-Werkzeug ohne Handelsentscheidung). Details in [docs/RESEARCH.md](docs/RESEARCH.md).

## Schnellstart auf dem eigenen Rechner

Du brauchst Python 3.11 oder neuer.

```bash
git clone https://github.com/hegestko/trading-agents-test.git
cd trading-agents-test
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[claude,alpaca,dev]"
cp .env.example .env
```

Erst ohne Konto und ohne Kosten testen (Mock-Agent, lokales Papierdepot):

```bash
pytest -q                                   # Tests, offline
agentdesk leaderboard                       # Strategien aus Papers vergleichen, echte Yahoo-Daten
agentdesk cycle                             # Vorschau: was würde der Agent heute tun?
agentdesk cycle --execute                   # Paper-Orders im lokalen Depot ausführen
agentdesk status                            # Papierdepot anzeigen
agentdesk papers                            # neue Papers zu LLM-Trading von arXiv
```

Dann mit Claude (braucht `ANTHROPIC_API_KEY` in der `.env`, siehe [docs/PLAN.md](docs/PLAN.md)):

```bash
agentdesk --agent claude decide NVDA        # eine Entscheidung mit Begründung, ungefähr 5 Cent
agentdesk --agent claude cycle              # ganze Watchlist, nur Vorschau
```

TradingAgents dazu installieren und ausprobieren:

```bash
pip install -e ".[tradingagents]"
# in .env: TRADINGAGENTS_LLM_PROVIDER=anthropic (und Modelle, siehe .env.example)
agentdesk --agent tradingagents decide NVDA
```

Einen Agenten über die Vergangenheit testen (mit `--max-calls` als Kostenbremse):

```bash
agentdesk --agent claude agent-backtest SPY --start 2025-01-01 --every 10 --max-calls 10
```

## Alle Befehle

| Befehl | Was er tut |
|---|---|
| `agentdesk decide TICKER` | Agent fragen, ohne zu handeln |
| `agentdesk cycle [--execute]` | Runde über die Watchlist, mit `--execute` Paper-Orders |
| `agentdesk status` | Papierdepot |
| `agentdesk leaderboard [--tickers ..] [--start ..] [--out datei.md]` | Strategien vergleichen |
| `agentdesk agent-backtest TICKER --start ..` | Agent historisch testen |
| `agentdesk papers [--topic llm]` | arXiv-Papers |
| `agentdesk bot` | Telegram-Bot starten |

`--offline` vor dem Befehl nutzt erfundene Kurse, z. B. wenn Yahoo nicht erreichbar ist.

## Telegram

Befehle im Chat: `/status`, `/frage NVDA`, `/runde` (Vorschau), `/handeln` (Paper-Orders),
`/rangliste`, `/papers`, `/watchlist SPY,AAPL`, `/pause`, `/weiter`. Mit `AUTO_TRADE=true`
läuft jeden Werktag um 15:30 New Yorker Zeit automatisch eine Runde und du bekommst das
Ergebnis aufs Handy. Einrichtung in [docs/PLAN.md](docs/PLAN.md).

## Server (Hetzner)

`docker compose up -d --build` startet den Bot dauerhaft. Schritt für Schritt in [docs/PLAN.md](docs/PLAN.md).

## Aufbau

```
agentdesk/
  agents/         mock, claude, tradingagents
  strategies/     regelbasierte Strategien aus Papers
  backtest.py     Tages-Backtest und Kennzahlen
  pipeline.py     Rangliste, "was läuft gerade", Agent-Backtest
  risk.py         Positionsgröße, Stop-Loss, nur long
  brokers/        lokales Papierdepot, Alpaca Paper
  live.py         eine Handelsrunde
  bot/telegram.py Telegram-Steuerung
  research/       arXiv-Papers
docs/PLAN.md      was du anlegen und mieten musst, Schritt für Schritt
docs/RESEARCH.md  TradingAgents und Alternativen im Vergleich
```

## Kennzahlen kurz erklärt

- **Rendite**: Gewinn über den ganzen Zeitraum.
- **CAGR**: durchschnittliche Rendite pro Jahr.
- **Sharpe**: Rendite pro Schwankung. Über 1 ist gut, um 0,5 ist Markt-Durchschnitt.
- **Max DD** (Drawdown): größter Verlust vom Hoch bis zum Tief. Zeigt, wie weh es tut.
- **Investiert**: wie viel Prozent der Zeit Geld im Markt war.

## Wichtig

Das hier ist ein Lern- und Spielprojekt. Ein guter Backtest heißt nicht, dass es live
funktioniert. Kosten, Verzögerungen und Zufall fressen viel. Erst Wochen mit Papiergeld
beobachten, dann weitersehen.

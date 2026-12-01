# Recherche: TradingAgents und Alternativen

Stand: 1. Dezember 2026. Zahlen (Sterne, Preise) wurden an diesem Tag auf den jeweiligen Seiten abgelesen.

## TradingAgents (TauricResearch)

- Open Source, Apache-2.0, sehr bekannt (über 100k GitHub-Sterne).
- **Version 0.7.1** (27. Oktober 2026, Python): das Multi-Agenten-System, um das es geht.
  Analysten (Markt, News, Social, Fundamentaldaten), Bull- und Bear-Forscher debattieren,
  ein Trader schlägt vor, ein Risiko-Team prüft, ein Portfolio-Manager entscheidet auf einer
  5er-Skala (Buy, Overweight, Hold, Underweight, Sell). Handelt nur in einer Simulation.
  Unterstützt OpenAI, Anthropic, Google, xAI, DeepSeek, OpenRouter, Ollama und andere.
- **Version 1.x** (seit Ende November 2026, `npm i -g @tauric/tradingagents`): ein
  Recherche-Assistent fürs Terminal. Laut eigener Seite "does not place trades".
  Der `main`-Branch auf GitHub ist jetzt diese Version.
- In diesem Repo ist deshalb **v0.7.1 per Git-Tag** eingebunden. Das PyPI-Paket
  `tradingagents` gehört zu einem Fork und ist nicht offiziell, also nicht nutzen.
- **tradingagents-ai.com** wird von den offiziellen Seiten (GitHub, tauricresearch.github.io,
  tauric.ai) nirgends verlinkt. Vermutlich eine inoffizielle Seite eines Dritten. Dort keine
  Keys oder Zahlungsdaten eingeben. Die echten Quellen: github.com/TauricResearch/TradingAgents
  und tauricresearch.github.io/TradingAgents.
- Kosten: keine offizielle Zahl. Eine Drittanbieter-Schätzung: 0,20 bis 0,80 $ pro Aktie und
  Lauf (mit einer Debattenrunde). Mehr Debattenrunden kosten entsprechend mehr.

## Andere KI-Trading-Projekte

| Projekt | Was es ist | Handelt? | Passt für dich? |
|---|---|---|---|
| virattt/ai-hedge-fund | Agenten im Stil bekannter Investoren (Buffett usw.), mit Backtester | nein, nur Simulation | gut zum Anschauen, braucht kostenpflichtigen Datenzugang |
| Alpaca MCP Server | lässt Claude Code oder Claude Desktop direkt mit Alpaca reden, Papiermodus Standard | Paper | spannend zum Spielen am Rechner, nicht ins Internet stellen |
| HKUDS AI-Trader | Plattform und Wettbewerb, auf der KI-Agenten Aktien, Krypto und mehr handeln | Paper | eher zum Zuschauen |
| Microsoft RD-Agent | KI schlägt Faktoren und Modelle vor und testet sie selbst (auf Qlib) | nein | am nächsten an "Papers finden und testen", aber aufwendig und auf China-Daten ausgerichtet |
| FinRL-Trading | Reinforcement Learning, mit Alpaca-Papiermodus | Paper | kein Sprachmodell, eher Machine Learning |
| FinRobot | erstellt Analystenberichte (Bewertungen) | nein | Recherche, kein Trading |
| FinGPT | Finanz-Sprachmodelle | nein | seit 2023 kaum gepflegt |
| Nof1 Alpha Arena | Turnier, in dem KI-Modelle gegeneinander handeln | | gut zum Lesen: die meisten Modelle haben verloren |

## Klassische Algo-Trading-Software (ohne KI)

| Projekt | Stärke |
|---|---|
| freqtrade | Krypto, Telegram-Steuerung und Papiermodus eingebaut, sehr verbreitet |
| Hummingbot | Krypto, Market Making |
| NautilusTrader | professioneller Backtest und Live-Handel (IBKR, Binance) |
| QuantConnect LEAN | große Plattform für Aktien, Optionen, Futures |
| vectorbt, backtesting.py, backtrader | Bibliotheken für Backtests |
| Jesse | Krypto, mit Telegram-Alarmen |

## Papierkonten (Broker)

| Broker | Papierkonto | Hinweis |
|---|---|---|
| **Alpaca** | gratis, weltweit nur mit E-Mail, 100k Spielgeld | beste API für Bots, in diesem Repo eingebaut |
| Interactive Brokers | Papierkonto erst nach Einzahlung ins echte Konto, sonst nur eine Testversion | gut, aber umständlich für den Anfang |
| Tradier | Sandbox mit 15 Min. verzögerten Kursen | braucht ein Tradier-Konto |

## Datenquellen

| Quelle | Kosten | Grenzen |
|---|---|---|
| yfinance (Yahoo) | gratis, kein Konto | inoffiziell, nur für privaten Gebrauch, News nur aktuell |
| Alpaca Market Data | gratis (Basis) | nur IEX-Börse, 200 Abfragen pro Minute |
| Finnhub | gratis Stufe | ca. 50 bis 60 Abfragen pro Minute |
| Alpha Vantage | gratis | nur 25 Abfragen pro Tag |
| FRED | gratis mit Konto | Makrodaten (Zinsen, Inflation) |

## Strategien aus Papers in diesem Repo

| Strategie | Paper | Idee |
|---|---|---|
| Golden Cross | Brock, Lakonishok & LeBaron (1992) | investiert, wenn 50-Tage-Schnitt über 200-Tage-Schnitt |
| Trendfilter 200 Tage | Faber (2007) | investiert, wenn Kurs über 200-Tage-Schnitt |
| Zeitreihen-Momentum | Moskowitz, Ooi & Pedersen (2012) | investiert, wenn die letzten 12 Monate positiv waren |
| RSI(2) | Connors & Alvarez (2009) | kauft starke Rücksetzer im Aufwärtstrend |
| Absolutes Momentum | Antonacci (2013) | investiert nur, wenn das Asset über 12 Monate gestiegen ist |

Die Pipeline (`agentdesk leaderboard`) testet alle auf deine Watchlist und zeigt, welche
gerade investiert sind. Neue Ideen von arXiv holt `agentdesk papers`.

## Ein wichtiger Haken bei KI-Backtests

Ein Sprachmodell hat beim Training gelesen, wie die Kurse weitergingen. Fragt man es nach
einer Entscheidung im Jahr 2024, "weiß" es oft schon, dass NVIDIA stark gestiegen ist.
Backtests mit KI-Agenten sehen deshalb besser aus, als sie live wären. Aussagekräftig ist
nur, was der Agent ab heute mit Papiergeld macht.

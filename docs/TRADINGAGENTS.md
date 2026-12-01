# TradingAgents: was man einstellen kann

TradingAgents (von TauricResearch) spielt eine kleine Investment-Firma nach. Mehrere KI-Rollen
arbeiten nacheinander an **einer** Aktie für **einen** Tag:

1. **Analysten** sammeln Infos: Markt (Kurs und Indikatoren), News, Social Media, Fundamentaldaten.
2. **Bull und Bear** diskutieren: einer sucht Gründe zum Kaufen, einer dagegen.
3. Ein **Research-Manager** fasst zusammen, ein **Trader** macht einen Vorschlag.
4. Ein **Risiko-Team** (vorsichtig, neutral, mutig) diskutiert den Vorschlag.
5. Ein **Portfolio-Manager** entscheidet: Buy, Overweight, Hold, Underweight oder Sell.

Unser Code macht daraus KAUFEN, HALTEN oder VERKAUFEN (Sell und Underweight heißt verkaufen,
nie short). Eingebunden ist die Python-Version 0.7.1. Die neue Version 1.x auf GitHub ist ein
Recherche-Werkzeug ohne Handelsentscheidung.

## Die Einstellungen (in der .env)

| Variable | Was sie macht | Empfehlung |
|---|---|---|
| `TRADINGAGENTS_LLM_PROVIDER` | Welcher KI-Anbieter | `anthropic` (nutzt deinen `ANTHROPIC_API_KEY`) |
| `TRADINGAGENTS_QUICK_THINK_LLM` | Modell für die vielen kleinen Schritte: Analysten, Debatten, Trader | `claude-haiku-5-5` (billig, schnell) |
| `TRADINGAGENTS_DEEP_THINK_LLM` | Modell für die zwei Chefs (Research- und Portfolio-Manager) | `claude-sonnet-5-5` |
| `TRADINGAGENTS_ANALYSTS` | Welche Analysten mitmachen: `market`, `news`, `social`, `fundamentals` | `market,news,fundamentals`. Jeder Analyst mehr kostet mehr. "social" bringt bei großen US-Aktien wenig. |
| `TRADINGAGENTS_MAX_DEBATE_ROUNDS` | Wie oft Bull und Bear hin und her reden | `1`. Mehr Runden = viel teurer, selten besser. |
| `TRADINGAGENTS_MAX_RISK_ROUNDS` | Runden im Risiko-Team | `1` |
| `TRADINGAGENTS_ANTHROPIC_EFFORT` | Wie gründlich Claude nachdenkt: `low`, `medium`, `high` | `low` zum Start, später `medium` testen |
| `TRADINGAGENTS_OUTPUT_LANGUAGE` | Sprache der Berichte | `German`. Die interne Debatte bleibt Englisch. |
| `TRADINGAGENTS_MAX_TOOL_ROUNDS` | Wie oft ein Analyst Daten nachladen darf | Standard `20` lassen |
| `TRADINGAGENTS_TEMPERATURE` | Wie "kreativ" die Antworten sind | nicht setzen |
| `FRED_API_KEY` | Makrodaten (Zinsen, Inflation) von der US-Notenbank St. Louis | optional, kostenlos bei fred.stlouisfed.org |

Die Kurse und Kennzahlen holt TradingAgents selbst (Yahoo, SEC-Berichte). Dafür brauchst du
keinen weiteren Account.

## Wie oft laufen lassen?

**Einmal am Tag**, kurz vor Börsenschluss (`SCHEDULE=daily`, `RUN_TIME_ET=15:30`). TradingAgents
arbeitet mit Tageskursen und hat eine Haltedauer von ungefähr 5 Tagen im Kopf. Alle 30 Minuten
würde nur Geld kosten und fast immer dasselbe ergeben.

Ein Lauf braucht pro Aktie einige Minuten und laut einer Drittanbieter-Schätzung 0,20 bis 0,80 $.
Bei 5 Aktien an 21 Handelstagen sind das grob 20 bis 80 $ im Monat. Erst mit einer Aktie testen:

```bash
agentdesk --agent tradingagents decide NVDA
```

## Meine Empfehlung

- Für **alle 30 Minuten**: den eigenen Claude-Agenten (`AGENT=claude`) mit Haiku 5.5. Billig,
  schnell, schaut sich bei jeder Runde Kurs, News und Position an.
- **TradingAgents** als zweite Meinung einmal am Tag, oder ein paar Tage parallel im Vergleich.
  Im Dashboard unter Einstellungen kannst du jederzeit wechseln.
- Immer dagegenhalten: Schlägt einer der Agenten die einfachen Regeln aus der Rangliste?

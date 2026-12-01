# Plan: Schritt für Schritt zum Papiergeld-Bot auf dem Server

Stand der Preise: 1. Dezember 2026, abgelesen auf den Seiten der Anbieter. Preise ändern sich.

## Überblick

| Phase | Was | Kosten |
|---|---|---|
| 1 | Lokal klonen, ohne Konten testen (Mock-Agent, lokales Depot) | 0 |
| 2 | Claude-Agent anschließen | ab 5 $ Guthaben, alle 30 Min. mit Haiku ca. 2 $ pro Monat |
| 3 | Telegram-Bot | 0 |
| 4 | Alpaca-Papierkonto (optional, statt lokalem Depot) | 0 |
| 5 | Auf Hetzner dauerhaft laufen lassen, Dashboard, Auto-Deploy | ca. 21 $ pro Monat |
| 6 | Wochen beobachten, Strategien vergleichen | |

Echtgeld ist kein Teil dieses Plans.

## Phase 1: lokal testen (heute, 10 Minuten)

Siehe Schnellstart in der [README](../README.md). Erst `pytest -q`, dann `agentdesk leaderboard`
und `agentdesk cycle`. Alles ohne Konto.

## Phase 2: Accounts, die du selbst anlegst

| Account | Wozu | Pflicht? | Wo |
|---|---|---|---|
| Anthropic API | Claude-Agent | ja, für `AGENT=claude` | console.anthropic.com, Guthaben ab 5 $ |
| Telegram-Bot | Steuerung per Handy | ja, für den Server | in Telegram: @BotFather |
| Alpaca Paper | echtes Papierkonto mit Marktsimulation | nein, lokales Depot geht auch | alpaca.markets |
| Hetzner Cloud | Server | ja, für Dauerbetrieb | hetzner.com/cloud |
| FRED | Makrodaten für TradingAgents | nein | fred.stlouisfed.org |
| OpenAI | nur falls TradingAgents mit OpenAI statt Claude | nein | platform.openai.com |

Alle Schlüssel trägst du nur in deine lokale `.env` ein (Vorlage: `.env.example`).
Nie in Chats, nie ins Repo.

### Anthropic

1. Konto auf console.anthropic.com anlegen, 5 $ Guthaben kaufen (Mindestbetrag, kein Gratis-Kontingent).
2. Unter "API Keys" einen Key erzeugen, in `.env` als `ANTHROPIC_API_KEY` eintragen.
3. Ein Ausgabenlimit in der Console setzen, z. B. 10 $ pro Monat.

Kosten (Preis pro Million Tokens, Eingabe/Ausgabe): Sonnet 5.5 2 $/10 $, Haiku 5.5 0,10 $/0,50 $.
Eine Entscheidung des Claude-Agenten liegt nach meiner Schätzung bei ca. 3 bis 6 Cent mit Sonnet,
mit Haiku unter 1 Cent. 5 Aktien jeden Werktag: grob 5 $ pro Monat mit Sonnet.
TradingAgents ist teurer, weil viele Agenten diskutieren. Eine Drittanbieter-Schätzung nennt
0,20 bis 0,80 $ pro Aktie und Lauf. Deshalb dort mit 1 bis 2 Aktien anfangen.

### Telegram

1. In Telegram @BotFather öffnen, `/newbot` senden.
2. Anzeigenamen wählen, dann einen Benutzernamen, der auf `bot` endet (z. B. `konstantin_paper_bot`).
3. BotFather schickt einen Token. In `.env` als `TELEGRAM_BOT_TOKEN`.
4. `agentdesk bot` starten, dem Bot `/id` schreiben, die Zahl als `TELEGRAM_CHAT_IDS` eintragen, Bot neu starten.
   Danach reagiert der Bot nur auf dich.

### Alpaca Paper (optional)

1. Auf alpaca.markets ein Konto anlegen. Ein reines Papierkonto geht weltweit nur mit E-Mail, ohne Einzahlung.
2. Im Dashboard oben auf "Paper" umschalten. Du startest mit 100.000 $ Spielgeld.
3. Dort API-Key und Secret erzeugen, in `.env` als `ALPACA_API_KEY` und `ALPACA_SECRET_KEY`, dazu `BROKER=alpaca`.

Vorteil gegenüber dem lokalen Depot: Alpaca simuliert echte Ausführungen zu Marktzeiten und
zeigt alles in einer schönen Oberfläche. Nachteil: Gebühren und Slippage werden nicht simuliert.

## Phase 3: Hetzner-Server, Dashboard, Auto-Deploy

Komplette Anleitung mit Kosten: [SETUP.md](SETUP.md). Empfehlung: Hetzner CPX11 in Ashburn (USA),
20,49 $ im Monat. Falls nicht verfügbar: CPX22 in Nürnberg, 19,49 €.

## Phase 4: beobachten und lernen

1. **Woche 1:** `AUTO_TRADE=false`. Jeden Tag `/runde` im Telegram: was würde der Agent tun und warum?
2. **Woche 2 bis 4:** `/weiter` schaltet die automatische Runde ein (Werktags 15:30 New York).
   Ergebnisse kommen aufs Handy und ins Dashboard, alles landet im Archiv `data/agentdesk.db`.
3. **Vergleichen:** Die GitHub Action `leaderboard` rechnet jeden Freitag die Rangliste der
   Strategien neu (`results/leaderboard.md`). Passt der Agent besser als eine einfache
   Trendregel? Wenn nicht, ist das auch ein Ergebnis.
4. **Ausbauen:** neue Strategie aus einem Paper in `agentdesk/strategies/__init__.py` ergänzen,
   `agentdesk leaderboard` zeigt sofort, wo sie steht.

## Ideen für später

- Zweiten Agenten parallel laufen lassen (z. B. Claude gegen TradingAgents) mit je eigenem Depot.
- Alpaca-MCP-Server: Claude Code direkt mit dem Alpaca-Papierkonto reden lassen (nur lokal, nicht ins Internet stellen).
- freqtrade, falls Krypto interessiert: hat Telegram und Papiermodus schon eingebaut.
- RD-Agent von Microsoft: lässt eine KI Strategien selbst vorschlagen und testen. Forschungsniveau, aufwendig.

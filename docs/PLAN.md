# Plan: Schritt für Schritt zum Papiergeld-Bot auf dem Server

Stand der Preise: 1. Dezember 2026, abgelesen auf den Seiten der Anbieter. Preise ändern sich.

## Überblick

| Phase | Was | Kosten |
|---|---|---|
| 1 | Lokal klonen, ohne Konten testen (Mock-Agent, lokales Depot) | 0 |
| 2 | Claude-Agent anschließen | ab 5 $ Guthaben, danach ca. 5 $ pro Monat |
| 3 | Telegram-Bot | 0 |
| 4 | Alpaca-Papierkonto (optional, statt lokalem Depot) | 0 |
| 5 | Auf Hetzner dauerhaft laufen lassen | ca. 20 bis 25 € pro Monat |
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

## Phase 3: Hetzner-Server

### Welcher Server

Für den Bot reichen 2 vCPU und 2 bis 4 GB RAM. Die KI läuft bei Anthropic, nicht auf dem Server.

Hetzner hat am 15. Juni 2026 die Preise stark erhöht, und die günstige CX-Reihe ist zur Zeit
"nicht verfügbar". Stand heute:

| Typ | Standort | Leistung | Preis pro Monat (ohne MwSt.) |
|---|---|---|---|
| **CPX22** (Empfehlung) | Deutschland oder Finnland | 2 vCPU, 4 GB, 80 GB | 19,49 € |
| CX23 (falls wieder verfügbar) | Deutschland oder Finnland | 2 vCPU, 4 GB | 5,49 € |
| CPX11 | USA | 2 vCPU, wohl 2 GB | 20,49 $ |

Dazu kommen 0,50 € pro Monat für die IPv4-Adresse. Der Standort ist für Tagesdaten egal.
Empfehlung: **CPX22 in Nürnberg oder Falkenstein**, Ubuntu 24.04. Wenn beim Bestellen CX23
angeboten wird, reicht der auch und kostet ein Viertel.

### Aufsetzen

1. Auf hetzner.com/cloud ein Konto anlegen, ein Projekt erstellen.
2. Auf deinem Rechner einen SSH-Schlüssel haben (`ssh-keygen -t ed25519`), den öffentlichen Teil
   (`~/.ssh/id_ed25519.pub`) bei Hetzner unter "Security, SSH Keys" hinterlegen.
3. Server anlegen: Ubuntu 24.04, Typ wie oben, SSH-Key auswählen. Unter "Cloud config" den
   Inhalt von `deploy/hetzner-cloud-init.yaml` einfügen. Das installiert Docker und eine Firewall.
4. Einloggen und das Repo holen. Weil es privat ist, brauchst du auf dem Server einen
   GitHub-Zugang, am einfachsten einen "Deploy Key" (Repo, Settings, Deploy keys, nur Lesen):

   ```bash
   ssh root@DEINE_SERVER_IP
   ssh-keygen -t ed25519 -f ~/.ssh/github -N ""
   cat ~/.ssh/github.pub    # bei GitHub als Deploy Key eintragen
   GIT_SSH_COMMAND="ssh -i ~/.ssh/github" git clone git@github.com:hegestko/trading-agents-test.git
   cd trading-agents-test
   cp .env.example .env && nano .env   # Keys eintragen
   docker compose up -d --build
   docker compose logs -f              # mit Strg+C raus, der Bot läuft weiter
   ```

5. In Telegram `/status` schicken. Antwortet der Bot, läuft alles.

### Updates einspielen

```bash
cd trading-agents-test
GIT_SSH_COMMAND="ssh -i ~/.ssh/github" git pull
docker compose up -d --build
```

## Phase 4: beobachten und lernen

1. **Woche 1:** `AUTO_TRADE=false`. Jeden Tag `/runde` im Telegram: was würde der Agent tun und warum?
2. **Woche 2 bis 4:** `/weiter` schaltet die automatische Runde ein (Werktags 15:30 New York).
   Ergebnisse kommen aufs Handy, alles landet in `data/journal.csv` und `data/decisions.jsonl`.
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

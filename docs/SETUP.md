# Anleitung: heute einrichten (Hetzner, Dashboard, Auto-Deploy)

Stand: 1. Dezember 2026. Preise habe ich an dem Tag auf den Seiten von Hetzner und Anthropic
abgelesen. Sie können sich ändern. Alles hier ist **Papiergeld**, es gibt keinen Weg zu echtem Geld.

Am Ende hast du:

- einen kleinen Server bei Hetzner in den USA, der rund um die Uhr läuft,
- dort einen Dienst, der während der Börsenzeit alle 30 Minuten (oder einmal am Tag) einen Agenten
  entscheiden lässt und im Papierdepot handelt,
- ein Archiv (eine SQLite-Datenbank) mit allen Strategien, Backtests, Entscheidungen und Orders,
- ein Web-Dashboard, das **nur du** von deinem PC aus öffnen kannst,
- automatisches Deployment: jede Änderung im GitHub-Repo landet von selbst auf dem Server.

Zeitbedarf: ungefähr 1 bis 2 Stunden, wenn du es zum ersten Mal machst.

---

## 0. Was kostet das pro Monat?

| Posten | Kosten pro Monat |
|---|---|
| Hetzner-Server **CPX11, USA** (2 CPU, 2 GB RAM, 40 GB) | 20,49 $ plus ca. 0,50 € für die IPv4-Adresse, ohne Steuern |
| oder größer: CPX21, USA (3 CPU, 4 GB RAM) | 37,49 $ plus IPv4 |
| Claude-Agent alle 30 Minuten, 5 Aktien, Modell **Haiku 5.5** | ca. 2 $ (Schätzung) |
| dasselbe mit Modell **Sonnet 5.5** (klüger, 20 mal teurer) | ca. 44 $ (Schätzung) |
| TradingAgents einmal am Tag, 5 Aktien (optional) | ca. 20 bis 80 $ (Schätzung eines Drittanbieters: 0,20 bis 0,80 $ pro Aktie und Lauf) |
| Mock-Agent und Regel-Strategien aus der Rangliste | 0 $ |
| Tailscale (privates Netz zwischen PC und Server) | 0 $ (Personal-Plan) |
| Telegram, Alpaca-Papierkonto, Yahoo-Kurse | 0 $ |
| GitHub (privates Repo, Actions im Freikontingent) | 0 $ |

**Realistischer Start: ca. 23 $ im Monat** (CPX11 plus Claude Haiku). Bei Anthropic musst du
mindestens 5 $ Guthaben kaufen, ein Gratis-Kontingent gibt es nicht.

So kommt die Claude-Schätzung zustande: Die Börse ist 6,5 Stunden offen, das sind 13 Runden
alle 30 Minuten. Bei 5 Aktien sind das 65 Entscheidungen am Tag, ca. 1.365 im Monat. Eine
Entscheidung braucht grob 12.000 Wörter-Bausteine (Tokens) Eingabe und 800 Ausgabe. Haiku 5.5
kostet 0,10 $ pro Million Eingabe-Tokens und 0,50 $ pro Million Ausgabe, Sonnet 5.5 kostet 2 $
und 10 $. Die echten Kosten siehst du im Dashboard unter "Live", Feld "API-Kosten diesen Monat".

Tipp: In der Anthropic-Konsole unter "Limits" ein Monatslimit setzen, z. B. 10 $. Dann kann
nichts aus dem Ruder laufen.

## Deine Fragen kurz beantwortet

**USA oder Deutschland?** Für dieses Projekt ist es fast egal. Der Agent entscheidet alle
30 Minuten, da spielen ein paar Millisekunden keine Rolle. Ich empfehle trotzdem **USA (Ashburn,
Virginia)**: nah an dir, nah an der US-Börse, an Alpaca und an Anthropic. Wenn Hetzner beim
Bestellen "nicht verfügbar" zeigt, nimm Hillsboro (USA West) oder Nürnberg mit dem Typ
**CPX22** (2 CPU, 4 GB, 19,49 €). Funktioniert genauso.

**Kann der Bot mein Max-Abo (200 $) nutzen?** Nein. Das Abo ist für dich persönlich: claude.ai
und Claude Code, wenn du selbst davor sitzt. Ein Programm, das allein auf dem Server läuft,
braucht einen **API-Key** mit eigenem Guthaben. Das ist so gewollt und auch günstig (siehe oben).
Was geht: Claude Code mit deinem Abo auf dem PC (und wenn du magst auch auf dem Server) nutzen,
um am Repo weiterzubauen.

**Was stelle ich bei TradingAgents ein?** Siehe [TRADINGAGENTS.md](TRADINGAGENTS.md).
Kurz: einmal am Tag, Analysten "market,news,fundamentals", schnelles Modell Haiku, tiefes Modell
Sonnet, eine Debattenrunde.

---

## 1. Repo auf den PC holen

Du brauchst [Git](https://git-scm.com/downloads) und Python 3.11 oder neuer.

```bash
git clone https://github.com/hegestko/trading-agents-test.git
cd trading-agents-test
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[claude,alpaca,ui,dev]"
cp .env.example .env
pytest -q                            # sollte "passed" zeigen
agentdesk dashboard                  # öffnet das Dashboard auf http://localhost:8501
```

Im Dashboard kannst du schon jetzt alles ausprobieren: Rangliste rechnen, eigene Strategie im
Labor bauen, eine Runde mit dem Mock-Agenten starten. Kostet nichts.

## 2. Accounts, die du selbst anlegst

| Account | Wozu | Wo |
|---|---|---|
| Hetzner Cloud | Server | hetzner.com/cloud |
| Tailscale | privater Zugang vom PC zum Server | tailscale.com (Login mit Google oder GitHub geht) |
| Anthropic API | Claude-Agent | console.anthropic.com, unter "Billing" 5 $ aufladen, unter "API Keys" Key erzeugen |
| Telegram-Bot (optional) | Meldungen aufs Handy | in Telegram @BotFather schreiben, `/newbot` |
| Alpaca Paper (optional) | Papierkonto mit echter Marktsimulation | alpaca.markets, Bereich "Paper Trading" |

Schlüssel und Passwörter schreibst du nur in die Datei `.env` auf dem Server und in GitHub
Secrets. Nie in den Chat, nie ins Repo.

## 3. SSH-Schlüssel auf dem PC erzeugen

SSH ist der sichere Fernzugang zum Server. Statt Passwort nutzt du ein Schlüsselpaar:
der private Teil bleibt auf deinem PC, der öffentliche Teil (`.pub`) kommt auf den Server.

```bash
ssh-keygen -t ed25519 -C "konstantin-pc"     # Enter drücken, ein Passwort für den Schlüssel ist gut
cat ~/.ssh/id_ed25519.pub                     # diese eine Zeile kopieren
```

## 4. Server bei Hetzner anlegen

1. Auf hetzner.com/cloud einloggen, ein Projekt anlegen, "Server hinzufügen".
2. **Standort:** Ashburn (USA). **Image:** Ubuntu 24.04. **Typ:** CPX11 (oder CPX21 für mehr Luft).
3. **SSH-Key:** den Inhalt von `id_ed25519.pub` einfügen.
4. **Cloud config:** den Inhalt von [`deploy/hetzner-cloud-init.yaml`](../deploy/hetzner-cloud-init.yaml)
   einfügen und dort `DEIN_PUBLIC_KEY` durch dieselbe `.pub`-Zeile ersetzen. Das richtet
   automatisch ein: Benutzer `trader`, kein Login als root, kein Login mit Passwort, Firewall,
   fail2ban, automatische Sicherheitsupdates, Docker, Tailscale.
5. **Firewall** (im selben Formular oder unter "Firewalls"): neue Firewall, eingehend nur
   **TCP 22** (SSH) erlauben, sonst nichts. Das ist eine zweite Sperre vor dem Server, wichtig,
   weil Docker die Firewall auf dem Server selbst teilweise umgeht.
6. Erstellen. Nach ca. 3 Minuten ist der Server fertig. Die IP-Adresse steht in der Übersicht.

Test vom PC:

```bash
ssh trader@DEINE_SERVER_IP
```

## 5. Tailscale verbinden (privater Weg zum Dashboard)

Tailscale baut ein privates Netz nur zwischen deinen Geräten. Das Dashboard ist damit nur
für dich erreichbar, nicht für das Internet.

1. Auf dem PC Tailscale installieren (tailscale.com/download) und einloggen.
2. Auf dem Server (du bist noch per SSH drin):
   ```bash
   sudo tailscale up            # zeigt einen Link, im Browser öffnen, mit demselben Konto bestätigen
   ```

## 6. Repo auf den Server holen

Das Repo ist privat, deshalb bekommt der Server einen eigenen Schlüssel, der nur lesen darf.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/github_repo -N "" -C "hetzner-nur-lesen"
cat ~/.ssh/github_repo.pub
```

Diese Zeile auf GitHub eintragen: Repo `trading-agents-test`, Settings, Deploy keys,
Add deploy key. Titel z. B. "Hetzner", **"Allow write access" NICHT anhaken**.

```bash
printf 'Host github.com\n  IdentityFile ~/.ssh/github_repo\n' >> ~/.ssh/config
git clone git@github.com:hegestko/trading-agents-test.git
cd trading-agents-test
cp .env.example .env
nano .env
```

## 7. Schlüssel in die .env auf dem Server

In `nano` mindestens das eintragen (Speichern: Strg+O, Enter, Strg+X):

```
AGENT=claude
ANTHROPIC_API_KEY=dein-key
CLAUDE_MODEL=claude-haiku-5-5
SCHEDULE=interval
INTERVAL_MIN=30
AUTO_TRADE=false
```

Optional Telegram (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_IDS`) und Alpaca (`BROKER=alpaca`,
`ALPACA_API_KEY`, `ALPACA_SECRET_KEY`). Ohne Alpaca läuft ein lokales Papierdepot mit 100.000 $.
Dann die Datei nur für dich lesbar machen:

```bash
chmod 600 .env
```

## 8. Erstes Deployment

```bash
bash deploy/deploy.sh
docker compose logs -f runner     # zuschauen, mit Strg+C raus (läuft weiter)
```

Jetzt laufen zwei Dienste: `runner` (Zeitplan, Telegram) und `dashboard`.

## 9. Dashboard am PC öffnen

**Weg A, Tailscale (empfohlen):** auf dem Server einmalig

```bash
sudo tailscale serve --bg 8501
```

Falls der Befehl zuerst einen Link zeigt, um HTTPS einzuschalten: Link öffnen, bestätigen,
Befehl nochmal ausführen. Dann zeigt er eine Adresse wie `https://SERVERNAME.DEIN-NETZ.ts.net`. Die öffnest du am PC
im Browser, solange Tailscale am PC läuft. Lesezeichen setzen, fertig.

**Weg B, SSH-Tunnel (geht immer):** am PC

```bash
ssh -N -L 8501:localhost:8501 trader@DEINE_SERVER_IP
```

Offen lassen und im Browser `http://localhost:8501` öffnen.

Im Dashboard:

- **Live:** Papierdepot, Kursverlauf, letzte Entscheidungen mit Begründung, API-Kosten.
  Unten die Strategien, die du "live mitlaufen" lässt.
- **Rangliste:** alle Strategien im Backtest, Vergleich der Kurven, Archiv aller Läufe.
- **Strategie-Labor:** eigene Strategie aus Bausteinen bauen (z. B. "Kurs über 200-Tage-Schnitt
  UND RSI(2) unter 10"), sofort backtesten, speichern, live mitlaufen lassen.
- **Einstellungen:** wer entscheidet (mock, claude, tradingagents oder eine Strategie aus der
  Rangliste), Watchlist, Automatik an oder aus, alle 30 Minuten oder einmal am Tag, Runde jetzt.

Erste Woche: Automatik aus lassen, ein paar Mal "Vorschau" drücken und die Begründungen lesen.
Dann Automatik an.

## 10. Auto-Deploy von GitHub einrichten

Danach wird jede Änderung auf `main` automatisch getestet und auf den Server gebracht.

Am PC einen eigenen Schlüssel nur für GitHub Actions erzeugen:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/agentdesk_ci -N "" -C "github-actions-deploy"
cat ~/.ssh/agentdesk_ci.pub
ssh-keyscan -t ed25519 DEINE_SERVER_IP          # Ausgabe für HETZNER_KNOWN_HOSTS
```

Auf dem Server in `~/.ssh/authorized_keys` eine neue Zeile anhängen (alles in eine Zeile,
am Ende die `.pub`-Zeile von eben):

```
command="/home/trader/trading-agents-test/deploy/deploy.sh",no-port-forwarding,no-X11-forwarding,no-agent-forwarding,no-pty ssh-ed25519 AAAA... github-actions-deploy
```

Damit darf dieser Schlüssel **nur** das Deploy-Skript starten, sonst nichts.

Auf GitHub: Repo, Settings, Secrets and variables, Actions, "New repository secret":

| Name | Wert |
|---|---|
| `HETZNER_HOST` | IP des Servers |
| `HETZNER_USER` | `trader` |
| `HETZNER_SSH_KEY` | Inhalt von `~/.ssh/agentdesk_ci` (der private Teil, ohne `.pub`) |
| `HETZNER_KNOWN_HOSTS` | Ausgabe von `ssh-keyscan` oben |

Test: auf GitHub unter Actions den Workflow "deploy" öffnen, "Run workflow". Grüner Haken heißt:
der Server hat den neuesten Stand. Solange die Secrets fehlen, wird der Schritt einfach
übersprungen.

## 11. So arbeiten wir weiter

- **Neue Idee, schnell:** im Dashboard im Strategie-Labor zusammenklicken. Kein Code nötig.
- **Neue Idee, größer** (neuer Agent, neue Datenquelle, neue Seite im Dashboard): schreib es mir
  hier. Ich baue es ins Repo, die Tests laufen, und nach dem Push auf `main` ist es ein paar
  Minuten später auf deinem Server. Du kannst auch selbst mit Claude Code am PC daran arbeiten.
- **Updates von Hand** (falls nötig): auf dem Server `cd trading-agents-test && bash deploy/deploy.sh`.
- **Daten sichern:** alles Wichtige liegt in `data/agentdesk.db` auf dem Server.
  Kopie auf den PC: `scp trader@DEINE_SERVER_IP:trading-agents-test/data/agentdesk.db .`
  Hetzner bietet auch automatische Backups an (20 % vom Serverpreis).

## 12. Sicherheit

Schon eingebaut:

- Login nur mit SSH-Schlüssel, kein Passwort, kein root-Login, fail2ban gegen Rate-Versuche.
- Zwei Firewalls (Hetzner und auf dem Server): nur SSH ist offen.
- Das Dashboard hört nur auf `127.0.0.1` des Servers. Aus dem Internet ist es nicht erreichbar,
  nur über Tailscale oder den SSH-Tunnel.
- Schlüssel liegen nur in `.env` auf dem Server (nur für `trader` lesbar) und in GitHub Secrets.
- Der GitHub-Schlüssel darf auf dem Server nur das Deploy-Skript starten. Der Server darf das
  Repo nur lesen.
- Automatische Sicherheitsupdates für Ubuntu.
- Im Code: nur Papiergeld, nur long, Stop-Loss, Positionslimit, Order-Limit pro Tag.

### Bevor jemals echtes Geld ins Spiel kommt

Das ist **nicht** Teil dieses Projekts. Aber falls du es später willst, gehört vorher mindestens dazu:

1. **SSH nur noch über Tailscale:** Port 22 in der Hetzner-Firewall schließen. Deploy dann über
   die Tailscale-GitHub-Action oder der Server holt sich Updates selbst.
2. **Broker-Key ohne Auszahlungsrecht**, nur Handel. Bei allen Konten (Broker, GitHub, Hetzner,
   Tailscale, Anthropic, E-Mail) Zwei-Faktor-Login an.
3. **Harte Limits beim Broker selbst** (Tagesverlust, Positionsgröße), nicht nur im Code.
4. **Not-Aus:** ein Befehl, der alles verkauft und die Automatik stoppt. Testen, bevor es zählt.
5. **Login fürs Dashboard** zusätzlich zu Tailscale, und keine Order-Knöpfe ohne Bestätigung.
6. **Überwachung:** Meldung aufs Handy, wenn der Dienst steht oder ein Fehler passiert.
7. **Backups** der Datenbank, und ein Protokoll jeder Order, das man nicht ändern kann.
8. **Klein anfangen** und Wochen auf Papier vergleichen: schlägt der Agent "einfach halten"?
9. Docker-Benutzer sind auf dem Server praktisch Admin. Für echtes Geld den Dienst
   ohne Docker-Gruppe betreiben oder einen eigenen Server nur dafür nehmen.

## Wenn etwas nicht geht

| Problem | Lösung |
|---|---|
| `ssh` sagt "Permission denied" | Stimmt der Key in der Cloud config? Mit `ssh -i ~/.ssh/id_ed25519 trader@IP` versuchen. |
| Dashboard lädt nicht | Auf dem Server `docker compose ps` und `docker compose logs dashboard`. |
| Keine Entscheidungen | Automatik an? Börse offen (9:30 bis 16:00 New York, Mo bis Fr)? `docker compose logs runner`. |
| Server zu langsam, Abstürze | In Hetzner auf CPX21 hochstufen (Server ausschalten, "Rescale"). |
| Deploy-Action rot | In Actions auf den Lauf klicken, die rote Zeile zeigt den Grund. Meist ein Secret. |

"""Web-Dashboard: Live-Depot, Rangliste, Strategie-Labor, Einstellungen.

Läuft auf dem Server nur auf localhost. Vom PC aus über Tailscale oder einen SSH-Tunnel
öffnen (siehe docs/SETUP.md). Es gibt absichtlich keinen öffentlichen Zugang.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone

import pandas as pd
import streamlit as st

from agentdesk import backtest, data, live, pipeline
from agentdesk.agents import make_agent
from agentdesk.brokers import make_broker
from agentdesk.config import Settings
from agentdesk.store import Store
from agentdesk.strategies import all_strategies, sync_builtin
from agentdesk.strategies.rules import BLOCKS, OPS, validate, weights_from_spec

st.set_page_config(page_title="agentdesk", page_icon="📈", layout="wide")


@st.cache_resource
def boot():
    s = Settings.from_env()
    store = Store(s.data_dir)
    sync_builtin(store)
    return s, store


S, STORE = boot()


def setting(key: str, default: str = "") -> str:
    return STORE.get_setting(key, default) or default


def watchlist() -> list[str]:
    return [t for t in setting("watchlist", ",".join(S.watchlist)).split(",") if t]


@st.cache_data(ttl=300, show_spinner=False)
def price(ticker: str) -> float:
    return data.latest_price(ticker)


def pct(x: float) -> str:
    return f"{x:+.1%}"


# ---------------------------------------------------------------------------
def page_live():
    st.header("Live: Papierdepot")
    st.caption("Alles hier ist Papiergeld. Die Seite aktualisiert sich jede Minute.")

    @st.fragment(run_every="60s")
    def body():
        broker = make_broker(S)
        pos = broker.positions()
        prices = {t: price(t) for t in pos}
        eq = broker.equity(prices)
        month_start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0).isoformat()
        c = st.columns(4)
        c[0].metric("Depotwert", f"{eq:,.0f} $", pct(eq / broker.start_cash() - 1))
        c[1].metric("Cash", f"{broker.cash():,.0f} $")
        c[2].metric("Live-Agent", setting("live_agent", S.agent))
        c[3].metric("API-Kosten diesen Monat", f"{STORE.api_cost_since(month_start):.2f} $")

        hist = pd.DataFrame(STORE.query("SELECT ts, equity FROM equity ORDER BY ts"))
        if not hist.empty:
            hist["ts"] = pd.to_datetime(hist["ts"])
            st.line_chart(hist.set_index("ts")["equity"], height=250)
        else:
            st.info("Noch keine Runde ausgeführt. Unter Einstellungen eine Runde starten oder Auto-Runden anschalten.")

        if pos:
            st.subheader("Positionen")
            st.dataframe(pd.DataFrame([
                {"Ticker": t, "Stück": p["qty"], "Einstand": round(p["avg_cost"], 2), "Kurs": round(prices[t], 2),
                 "Gewinn": pct(prices[t] / p["avg_cost"] - 1), "Wert $": round(p["qty"] * prices[t], 0)}
                for t, p in pos.items()]), hide_index=True, width="stretch")

        st.subheader("Letzte Entscheidungen")
        dec = pd.DataFrame(STORE.query(
            "SELECT ts, ticker, action, conviction, reason, source, cost_usd FROM decisions ORDER BY id DESC LIMIT 50"))
        if dec.empty:
            st.write("Noch keine.")
        else:
            dec.columns = ["Zeit (UTC)", "Ticker", "Aktion", "Überzeugung", "Begründung", "Agent", "Kosten $"]
            st.dataframe(dec, hide_index=True, width="stretch")

        fills = pd.DataFrame(STORE.query(
            "SELECT ts, ticker, side, qty, price, reason FROM fills ORDER BY id DESC LIMIT 30"))
        if not fills.empty:
            st.subheader("Ausgeführte Paper-Orders")
            fills.columns = ["Zeit (UTC)", "Ticker", "Seite", "Stück", "Preis", "Grund"]
            st.dataframe(fills, hide_index=True, width="stretch")

    body()

    st.subheader("Strategien, die auf Papier mitlaufen")
    active = [r for r in STORE.strategies() if r["active_since"]]
    if not active:
        st.write("Keine. Im Strategie-Labor eine Strategie auf 'live mitlaufen' stellen.")
        return
    strategies = all_strategies(STORE)
    tick = st.selectbox("Ticker", watchlist(), key="fwd_ticker")
    curves = {}
    for r in active:
        if r["name"] not in strategies:
            continue
        since = r["active_since"]
        df = data.history(tick, pipeline.default_start(2))
        w = strategies[r["name"]].weights(df)
        df_s, w_s = df[df.index >= pd.Timestamp(since)], w[w.index >= pd.Timestamp(since)]
        if len(df_s) < 2:
            st.write(f"{r['name']}: läuft seit {since}, noch zu wenig Tage.")
            continue
        res = backtest.run(df_s, w_s, r["name"], tick)
        curves[f"{r['name']} (seit {since})"] = res.equity / res.equity.iloc[0] * 100
    if curves:
        st.line_chart(pd.DataFrame(curves), height=250)
        st.caption("Startwert 100. Signal vom Tagesschluss, gilt ab dem nächsten Tag.")


# ---------------------------------------------------------------------------
def page_leaderboard():
    st.header("Rangliste: Strategien im Vergleich")
    with st.expander("Neuen Backtest starten", expanded=not STORE.latest_backtests()):
        with st.form("bt"):
            tickers = st.text_input("Ticker (Komma-getrennt)", ",".join(watchlist()))
            start = st.date_input("Start", date.fromisoformat(pipeline.default_start(10)))
            cost = st.number_input("Kosten pro Umschichtung (Basispunkte)", 0.0, 50.0, 5.0)
            go = st.form_submit_button("Alle Strategien backtesten und archivieren")
        if go:
            tl = [t.strip().upper() for t in tickers.split(",") if t.strip()]
            with st.spinner("Rechne..."):
                pipeline.run_strategies(tl, start.isoformat(), cost_bps=cost, store=STORE)
            st.success("Fertig, im Archiv gespeichert.")

    rows = STORE.latest_backtests()
    if not rows:
        st.info("Noch keine Backtests im Archiv.")
        return
    df = pd.DataFrame(rows)
    tickers = sorted(df["ticker"].unique())
    sel = st.multiselect("Ticker filtern", tickers, default=tickers)
    view = df[df["ticker"].isin(sel)].copy()
    table = pd.DataFrame({
        "Strategie": view["strategy"], "Ticker": view["ticker"], "Zeitraum": view["start"] + " bis " + view["end"],
        "Rendite": (view["total_return"] * 100).round(1), "CAGR %": (view["cagr"] * 100).round(1),
        "Sharpe": view["sharpe"].round(2), "Max DD %": (view["max_dd"] * 100).round(1),
        "Trades": view["trades"], "Investiert %": (view["exposure"] * 100).round(0)})
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Sharpe = Rendite pro Schwankung (über 1 ist gut). Max DD = größter Verlust vom Hoch. "
               "CAGR = Rendite pro Jahr.")

    st.subheader("Depotverlauf vergleichen")
    t = st.selectbox("Ticker", tickers)
    sub = df[df["ticker"] == t]
    pick = st.multiselect("Strategien", list(sub["strategy"]), default=list(sub["strategy"])[:4])
    curves = {}
    for _, r in sub[sub["strategy"].isin(pick)].iterrows():
        eq = pd.Series(json.loads(r["equity"]))
        eq.index = pd.to_datetime(eq.index)
        curves[r["strategy"]] = eq
    if curves:
        st.line_chart(pd.DataFrame(curves), height=350)

    with st.expander("Archiv: alle Backtests"):
        allb = pd.DataFrame(STORE.query(
            "SELECT id, created_at, strategy, ticker, start, end, sharpe, cagr, max_dd FROM backtests ORDER BY id DESC"))
        st.dataframe(allb, hide_index=True, width="stretch")


# ---------------------------------------------------------------------------
def cond_rows(prefix: str, n: int, defaults: list[tuple]) -> list[dict]:
    out = []
    for i in range(n):
        d = defaults[i] if i < len(defaults) else ("", ">", "")
        c = st.columns([3, 1, 3])
        left = c[0].text_input("Links", d[0], key=f"{prefix}l{i}", label_visibility="collapsed",
                               placeholder="z. B. close")
        op = c[1].selectbox("Vergleich", list(OPS), index=list(OPS).index(d[1]), key=f"{prefix}o{i}",
                            label_visibility="collapsed")
        right = c[2].text_input("Rechts", d[2], key=f"{prefix}r{i}", label_visibility="collapsed",
                                placeholder="z. B. sma:200 oder 30")
        if left.strip() and right.strip():
            out.append({"left": left.strip(), "op": op, "right": right.strip()})
    return out


def page_lab():
    st.header("Strategie-Labor")
    st.write("Eigene Strategie aus Bausteinen bauen, sofort backtesten und speichern. "
             "Gespeicherte Strategien erscheinen in der Rangliste und können live auf Papier mitlaufen.")
    st.caption("Bausteine: " + ", ".join(BLOCKS) + ", oder eine Zahl. N = Anzahl Tage.")

    name = st.text_input("Kurzname (nur a-z, 0-9, _)", "meine_idee")
    title = st.text_input("Titel", "Trend plus Rücksetzer")
    idea = st.text_area("Idee in eigenen Worten", "Im Aufwärtstrend kaufen, wenn der Kurs kurz überverkauft ist.")
    paper = st.text_input("Quelle (Paper, Video, eigene Idee)", "eigene Idee")
    st.markdown("**Einstieg, wenn ALLE Regeln stimmen**")
    entry = cond_rows("e", 3, [("close", ">", "sma:200"), ("rsi:2", "<", "10")])
    st.markdown("**Ausstieg, wenn EINE Regel stimmt** (leer lassen: raus, sobald der Einstieg nicht mehr gilt)")
    exit_ = cond_rows("x", 2, [("close", ">", "sma:5")])
    spec = {"entry": entry, "exit": exit_}

    c = st.columns(3)
    tickers = c[0].text_input("Backtest auf", ",".join(watchlist()[:3]))
    start = c[1].date_input("Ab", date.fromisoformat(pipeline.default_start(10)), key="lab_start")
    if c[2].button("Backtest-Vorschau"):
        try:
            validate(spec)
            res_rows, curves = [], {}
            for t in [x.strip().upper() for x in tickers.split(",") if x.strip()]:
                df = data.history(t, start.isoformat())
                r = backtest.run(df, weights_from_spec(df, spec), name, t)
                bh = backtest.run(df, pd.Series(1.0, index=df.index), "buy_hold", t)
                res_rows += [r.row(), bh.row()]
                curves[f"{name} {t}"], curves[f"buy_hold {t}"] = r.equity, bh.equity
            st.dataframe(pd.DataFrame(res_rows), hide_index=True, width="stretch")
            st.line_chart(pd.DataFrame(curves), height=300)
        except Exception as exc:
            st.error(f"Regel ungültig: {exc}")

    if st.button("Strategie speichern", type="primary"):
        if not re.fullmatch(r"[a-z0-9_]{3,40}", name):
            st.error("Kurzname: 3 bis 40 Zeichen, nur a-z, 0-9 und _")
        elif name in {s["name"] for s in STORE.strategies() if s["kind"] == "builtin"}:
            st.error("Name ist schon eine eingebaute Strategie")
        else:
            try:
                validate(spec)
                STORE.upsert_strategy(name, title, paper, idea, "rules", spec)
                st.success(f"Gespeichert. Unter Rangliste mit backtesten, oder unten live mitlaufen lassen.")
            except Exception as exc:
                st.error(f"Regel ungültig: {exc}")

    st.divider()
    st.subheader("Alle Strategien")
    for r in STORE.strategies():
        with st.container(border=True):
            c = st.columns([5, 2, 1])
            c[0].markdown(f"**{r['title']}** (`{r['name']}`, {'eingebaut' if r['kind'] == 'builtin' else 'eigene'})  \n"
                          f"{r['idea']}  \nQuelle: {r['paper']}")
            if r["spec"]:
                c[0].code(json.dumps(r["spec"], ensure_ascii=False), language="json")
            on = c[1].toggle("live mitlaufen", value=bool(r["active_since"]), key=f"act_{r['name']}",
                             help="Zeigt ab heute im Live-Bereich, wie sich die Strategie auf Papier schlägt.")
            if on and not r["active_since"]:
                STORE.set_active(r["name"], date.today().isoformat())
                st.rerun()
            if not on and r["active_since"]:
                STORE.set_active(r["name"], None)
                st.rerun()
            if r["kind"] == "rules" and c[2].button("Löschen", key=f"del_{r['name']}"):
                STORE.delete_strategy(r["name"])
                st.rerun()


# ---------------------------------------------------------------------------
def page_settings():
    st.header("Einstellungen")
    agents = ["mock", "claude", "tradingagents"] + [f"rule:{n}" for n in all_strategies(STORE)]
    cur = setting("live_agent", S.agent)
    with st.form("settings"):
        agent = st.selectbox("Wer entscheidet im Papierdepot?", agents, index=agents.index(cur) if cur in agents else 0,
                             help="mock: kostenlos. claude: eigener KI-Agent. tradingagents: Multi-Agenten-Framework. "
                                  "rule:...: eine Strategie aus der Rangliste.")
        wl = st.text_input("Watchlist", ",".join(watchlist()))
        auto = st.toggle("Automatische Runden", value=setting("auto") == "1")
        sched = st.radio("Wann?", ["daily", "interval"], index=0 if setting("schedule", "daily") == "daily" else 1,
                         format_func=lambda x: f"einmal täglich um {S.run_time_et} New York" if x == "daily"
                         else "alle X Minuten während der Börsenzeit")
        interval = st.number_input("Minuten (bei 'alle X Minuten')", 5, 390, int(setting("interval_min", "30")))
        if st.form_submit_button("Speichern", type="primary"):
            STORE.set_setting("live_agent", agent)
            STORE.set_setting("watchlist", ",".join(t.strip().upper() for t in wl.split(",") if t.strip()))
            STORE.set_setting("auto", "1" if auto else "0")
            STORE.set_setting("schedule", sched)
            STORE.set_setting("interval_min", str(int(interval)))
            st.success("Gespeichert. Der Dienst auf dem Server übernimmt es bei der nächsten Runde.")

    n = len(watchlist())
    if setting("schedule") == "interval":
        runs = 390 // max(5, int(setting("interval_min", "30"))) + 1
    else:
        runs = 1
    st.caption(f"Grobe Rechnung: {runs} Runden x {n} Aktien = {runs * n} Entscheidungen pro Handelstag, "
               f"ca. {runs * n * 21} pro Monat. Kosten pro Entscheidung siehst du im Live-Bereich.")

    st.subheader("Jetzt eine Runde")
    c = st.columns(2)
    preview, execute = c[0].button("Vorschau (nichts handeln)"), c[1].button("Ausführen (Paper-Orders)")
    if preview or execute:
        with st.spinner("Agent denkt..."):
            agent_obj = make_agent(setting("live_agent", S.agent), S, STORE)
            r = live.run_cycle(S, agent_obj, make_broker(S), watchlist(), execute=execute, store=STORE)
        st.code(live.format_cycle(r))


PAGES = {"Live": page_live, "Rangliste": page_leaderboard, "Strategie-Labor": page_lab, "Einstellungen": page_settings}
choice = st.sidebar.radio("Bereich", list(PAGES))
st.sidebar.caption("Nur Papiergeld. Nur long.")
PAGES[choice]()

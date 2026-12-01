"""Broker: führt Paper-Orders aus. Es gibt keinen Echtgeld-Broker in diesem Repo.

- local:  eigenes Papierdepot in data/paper_ledger.json. Kein Konto nötig.
- alpaca: Alpaca Paper Trading (kostenloses Papierkonto, simuliertes Geld).
"""

from __future__ import annotations

from agentdesk.config import PAPER_ONLY, Settings


def make_broker(settings: Settings):
    assert PAPER_ONLY
    if settings.broker == "local":
        from agentdesk.brokers.local_paper import LocalPaperBroker

        return LocalPaperBroker(settings.data_dir, settings.starting_cash)
    if settings.broker == "alpaca":
        from agentdesk.brokers.alpaca_paper import AlpacaPaperBroker

        return AlpacaPaperBroker()
    raise ValueError(f"Unbekannter Broker: {settings.broker} (local, alpaca)")

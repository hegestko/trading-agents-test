"""Neue Papers zu Trading-Strategien von arXiv holen (kostenlos, ohne Konto).

Das ist der erste Schritt der Pipeline "Papers finden, testen, vergleichen".
Ein Paper wird nicht automatisch zu Code. Was davon testbar ist, kommt als neue
Strategie in agentdesk/strategies (oder lässt sich später mit Claude umsetzen).
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

ARXIV = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom"}

TOPICS = {
    "llm": 'cat:q-fin.TR AND (abs:"large language model" OR abs:LLM OR abs:agent)',
    "momentum": "cat:q-fin.TR AND (abs:momentum OR abs:trend)",
    "all": "cat:q-fin.TR",
}


def fetch(topic: str = "llm", limit: int = 15) -> list[dict]:
    query = TOPICS.get(topic, topic)
    r = requests.get(ARXIV, params={"search_query": query, "sortBy": "submittedDate",
                                    "sortOrder": "descending", "max_results": limit}, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.text)
    out = []
    for e in root.findall("a:entry", NS):
        out.append({
            "title": " ".join(e.findtext("a:title", "", NS).split()),
            "date": e.findtext("a:published", "", NS)[:10],
            "authors": [a.findtext("a:name", "", NS) for a in e.findall("a:author", NS)][:4],
            "summary": " ".join(e.findtext("a:summary", "", NS).split())[:500],
            "url": e.findtext("a:id", "", NS),
        })
    return out


def save(papers: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(papers, indent=2, ensure_ascii=False))


def format_list(papers: list[dict], n: int = 8) -> str:
    if not papers:
        return "Keine Papers gefunden."
    return "\n".join(f"- {p['date']} {p['title']}\n  {p['url']}" for p in papers[:n])

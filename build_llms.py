#!/usr/bin/env python3
"""Regenerate BOTH llms.txt (the curated index) and llms-full.txt (the full
corpus) from entities.json, so neither can drift from the data by hand.

History: llms-full.txt had drifted (stale statuses/dates; Oct 2026). llms.txt
was hand-maintained and its per-entity descriptions were cut mid-word
("Group CEO Mahmood Al Ha"), the single biggest trust problem a blind AI
audit flagged (Dec 2026). Both files are now generated: full descriptions, a
file-level freshness stamp, a scope line with counts, the machine-access
surface and a corrections path. Order: by type, then name. The site is
recognised from sitemap.xml, so the same file serves both repos.

Run from the repo root after any entities.json change, then ./guard.sh.
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
DIRS = {"operator": "operators", "aircraft": "aircraft", "vertiport": "vertiports",
        "route": "routes", "regulator": "regulators", "answer": "explainers"}
SECTION = {"operator": "Operators", "aircraft": "Aircraft", "vertiport": "Vertiports",
           "route": "Routes", "regulator": "Regulators", "answer": "Explainers"}
ORDER = list(DIRS)

SITES = {
    "evtolemirates.com": {
        "title": "UAE eVTOL",
        "summary": ("Independent primary-source reference for eVTOL infrastructure in the United Arab "
                    "Emirates: operators, aircraft, vertiports, routes and regulators across Dubai and "
                    "Abu Dhabi. Every claim traces to a named primary source. No aggregation, no invented "
                    "launch dates."),
        "scope": "across Dubai and Abu Dhabi",
        "sister": "https://qatarevtol.com",
        "doi": "https://doi.org/10.5281/zenodo.22068156",
        "mail": "hello@evtolemirates.com",
    },
    "qatarevtol.com": {
        "title": "Qatar eVTOL",
        "summary": ("Independent primary-source reference for eVTOL (electric vertical take-off and "
                    "landing) infrastructure in Qatar: operators, aircraft, vertiports, routes and "
                    "regulators. Every claim traces to a named primary source (operator press releases, "
                    "regulator filings, government statements). No aggregation, no invented launch dates."),
        "scope": "in Qatar",
        "sister": "https://evtolemirates.com",
        "doi": "https://doi.org/10.5281/zenodo.22068077",
        "mail": "hello@qatarevtol.com",
    },
}
BAR = ("Editorial bar: contracted, built, flight-tested, or regulated — each backed by named "
       "primary-source documentation. Entities that fail the bar are listed, with reasons, on the "
       "Did-Not-Make-The-Cut page.")


def host():
    return re.search(r"<loc>https://([^/<]+)", (ROOT / "sitemap.xml").read_text(encoding="utf-8")).group(1)


def clean(text):
    return re.sub(r"\s+", " ", (text or "").strip())


def counts_line(entities, cfg):
    parts = []
    for t in ORDER:
        c = sum(1 for e in entities if e["entity_type"] == t)
        if c:
            label = SECTION[t].lower()
            parts.append(f"{c} {label[:-1] if c == 1 and label.endswith('s') else label}")
    return f"Scope: {len(entities)} entities {cfg['scope']} — " + ", ".join(parts) + "."


def ordered(entities):
    return sorted(entities, key=lambda e: (ORDER.index(e["entity_type"]), e["name"].lower()))


def machine_access(site, cfg):
    return "\n".join([
        "## Machine access",
        "The full corpus is open data under CC BY 4.0 — reuse freely, attribution the only condition.",
        f"- [Dataset documentation & methodology]({site}/data.html): what is in it, the primary-source-only standard, per-record verification dates, and how to cite.",
        f"- [entities.json]({site}/entities.json): full dataset — every entity, five-language i18n block, and the complete source list per claim.",
        f"- [entities.csv]({site}/entities.csv): flat export, one row per entity.",
        f"- [API index]({site}/api/index.json): per-entity records at {site}/api/{{type}}/{{slug}}.json — type is one of operator, aircraft, vertiport, route, regulator, answer. Static, read-only, CORS-open. Schema: [OpenAPI]({site}/.well-known/openapi.json).",
        f"- [MCP server]({site}/.well-known/mcp.json): streamable-HTTP JSON-RPC at {site}/mcp — tools get_entity, search_entities and list_changes; tool schemas are in the OpenAPI/MCP manifest.",
        f"- Change feeds: [changes.xml]({site}/changes.xml) logs every dated status transition (human view: {site}/changes.html); [feed.xml]({site}/feed.xml) lists recently re-verified entities.",
        f"- DOI (cite the dataset): {cfg['doi']} (Zenodo, resolves to the latest version).",
        f"- [llms-full.txt]({site}/llms-full.txt): every entity — status, location, facts and sources — flattened into one file for ingestion.",
        f"- [Sitemap]({site}/sitemap.xml)",
    ])


def contact(site, cfg):
    return f"Methodology & verification standard: {site}/data.html · Corrections: {cfg['mail']}"


def build_index(entities, site, cfg, stamp):
    out = [
        f"# {cfg['title']} — {site.replace('https://', '')}",
        "",
        f"> {cfg['summary']}",
        "",
        f"Last updated: {stamp}. Continuously re-verified — every entity below carries its own "
        f"verification date, and {site}/changes.xml logs each dated status change.",
        counts_line(entities, cfg),
        BAR,
        contact(site, cfg),
        f"Languages: English (canonical), Arabic (/ar/), French (/fr/), German (/de/), Chinese (/zh/). Sister site: {cfg['sister']}",
        "",
        machine_access(site, cfg),
    ]
    for t in ORDER:
        rows = [e for e in ordered(entities) if e["entity_type"] == t]
        if not rows:
            continue
        out += ["", f"## {SECTION[t]}"]
        for e in rows:
            out.append(f"- [{e['name']}]({site}/{DIRS[t]}/{e['slug']}.html): {clean(e['meta_description'])}")
    return "\n".join(out) + "\n"


def block(e, site):
    lines = [
        f"## {e['name']}",
        f"Type: {e['entity_type']} | Status: {e['status']} | City: {e.get('city') or '—'} | "
        f"Country: {e.get('country') or '—'} | Last verified: {e['last_verified']}",
    ]
    if e.get("latitude") is not None and e.get("longitude") is not None:
        lines.append(f"Coordinates: {e['latitude']}, {e['longitude']}")
    lines.append(f"Summary: {clean(e['meta_description'])}")
    if e.get("facts"):
        lines.append("Facts: " + " · ".join(f"{f['k']}: {f['v']}" for f in e["facts"]))
    lines.append("Primary sources:")
    for s in e["sources"]:
        lines.append(f"- {s['name']} ({s['type']}), accessed {s['accessed']}" + (f": {s['url']}" if s.get("url") else ""))
    lines.append(f"Page: {site}/{DIRS[e['entity_type']]}/{e['slug']}.html")
    return "\n".join(lines)


def build_full(entities, site, cfg, stamp):
    head = "\n".join([
        f"# {cfg['title']} — full data",
        "",
        f"> {cfg['summary']}",
        "",
        f"Generated: {stamp}T00:00:00.000Z from entities.json. {counts_line(entities, cfg)}",
        "Each entity below lists type, status, location, last-verified date, fact atoms and every "
        f"primary source. Index and machine-access surface: {site}/llms.txt",
        contact(site, cfg),
        "",
    ])
    return head + "\n" + "\n\n".join(block(e, site) for e in ordered(entities)) + "\n"


def main():
    h = host()
    cfg = SITES[h]
    site = "https://" + h
    entities = json.loads((ROOT / "entities.json").read_text(encoding="utf-8"))["entities"]
    stamp = max(e["last_verified"] for e in entities)
    (ROOT / "llms.txt").write_text(build_index(entities, site, cfg, stamp), encoding="utf-8")
    (ROOT / "llms-full.txt").write_text(build_full(entities, site, cfg, stamp), encoding="utf-8")
    print(f"llms.txt + llms-full.txt: {len(entities)} entities, stamp {stamp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

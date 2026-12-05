#!/usr/bin/env python3
"""Prepare a Claude review of Policy Tracker entries.

scripts/build.py already validates the data: required fields, duplicate ids, date
formats, unknown link targets, and status against amend/revoke links. Run it first.
This script adds the checks build.py does not make, and picks the entries to review:

  source   source_type is portal-search (a placeholder, not the document itself)
  status   status never checked, or checked more than --stale-days ago
  dates    partial dates (YYYY or YYYY-MM) still to confirm
  dupes    the same instrument under two ids (same country, doc type and number,
           or the same original title)
  values   summaries that state numbers, each to be checked against the text

Then it lists a review sample. Entries with amend/revoke links come first, as in the
reviewer view, then the rest, spread across countries.

Usage (from the repository root):
    python3 .claude/skills/policy-tracker-review/scripts/review_prep.py
    python3 .claude/skills/policy-tracker-review/scripts/review_prep.py --country ID --topic rooftop-solar
    python3 .claude/skills/policy-tracker-review/scripts/review_prep.py --ids ID-PERMEN-ESDM-2024-02,ID-UU-2009-30

Standard library only. Read-only: it never writes to data/.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2})?$")
# Values in summaries (65%, 500 MW, 20 years). Instrument numbers such as 50/2017,
# "No. 11" or "Law 6" are references, not values, and are skipped.
NUMBER = re.compile(
    r"(?<![\w.#/-])(?<!No\. )(?<!Law )(?<!Decree )(?<!Regulation )(?<!Circular )(?<!Decision )"
    r"\d[\d,]*(?:\.\d+)?(?![\d,.]|\s?/\s?\d)\s?(?:%|percent|MW|GW|kW|kWh|MWh|GWh|TWh|years?|months?|days?)?"
)


def split(v: str) -> list[str]:
    return [x.strip() for x in (v or "").split(";") if x.strip()]


def load(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def norm(s: str) -> str:
    return re.sub(r"\W+", " ", (s or "").lower()).strip()


def checks(rules: list[dict], today: dt.date, stale_days: int) -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for r in rules:
        rid = r["id"]
        if r.get("source_type") == "portal-search":
            out["source"].append((rid, "source_url is a portal search, not the document"))
        checked = r.get("status_checked", "")
        try:
            age = (today - dt.date.fromisoformat(checked)).days if checked else None
        except ValueError:
            age = None
        if age is None:
            out["status"].append((rid, "status never checked"))
        elif age > stale_days:
            out["status"].append((rid, f"status last checked {checked} ({age} days ago)"))
        for f in ("date_signed", "date_in_force"):
            if PARTIAL_DATE.match(r.get(f, "")):
                out["dates"].append((rid, f"{f} is partial ({r[f]})"))
        nums = [n.strip() for n in NUMBER.findall(r.get("summary_english", "")) if not re.fullmatch(r"(19|20)\d{2}", n.strip())]
        if nums:
            out["values"].append((rid, "summary states " + ", ".join(dict.fromkeys(nums))))
    # Possible duplicates. Unnumbered instruments, numbered revisions (-REV1, -REV2)
    # and several resolutions from one meeting legitimately share a number, so a
    # shared number counts only when the English titles are also alike.
    by_id = {r["id"]: r for r in rules}
    by_number, by_title = defaultdict(list), defaultdict(list)
    for r in rules:
        number = r.get("number", "")
        if re.search(r"\d", number) and not re.search(r"unnumbered|no number", number, re.I):
            by_number[(r["country"], norm(r.get("doc_type")), norm(number))].append(r["id"])
        if r.get("title_original"):
            by_title[norm(r["title_original"])].append(r["id"])
    seen = set()
    for ids in by_number.values():
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if re.sub(r"-REV\d+$", "", a) == re.sub(r"-REV\d+$", "", b):
                    continue
                if similarity(by_id[a].get("title_english"), by_id[b].get("title_english")) >= 0.6:
                    seen.add((a, b))
                    out["dupes"].append((f"{a}, {b}", "same country, doc type and number, similar titles"))
    for ids in by_title.values():
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if (a, b) not in seen and re.sub(r"-REV\d+$", "", a) != re.sub(r"-REV\d+$", "", b):
                    out["dupes"].append((f"{a}, {b}", "same original title"))
    return out


def similarity(x: str, y: str) -> float:
    a, b = set(norm(x).split()), set(norm(y).split())
    return len(a & b) / len(a | b) if a and b else 0.0


def sample(rules: list[dict], size: int) -> list[dict]:
    linked = [r for r in rules if r.get("amends") or r.get("revokes")]
    rest = [r for r in rules if not (r.get("amends") or r.get("revokes"))]
    picked = linked[:size]
    by_country = defaultdict(list)
    for r in rest:
        by_country[r["country"]].append(r)
    while len(picked) < size and any(by_country.values()):
        for c in sorted(by_country):
            if by_country[c] and len(picked) < size:
                picked.append(by_country[c].pop(0))
    return picked


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rules", default="data/rules.csv")
    p.add_argument("--country", action="append", help="limit to a country code (repeatable)")
    p.add_argument("--topic", action="append", help="limit to a topic id (repeatable)")
    p.add_argument("--ids", help="comma-separated ids to review (overrides sampling)")
    p.add_argument("--unverified-only", action="store_true", default=True)
    p.add_argument("--stale-days", type=int, default=180)
    p.add_argument("--sample", type=int, help="sample size (default: max(20, 10%% of entries in scope))")
    p.add_argument("--today", help="YYYY-MM-DD (default: today)")
    a = p.parse_args(argv)

    rules = load(Path(a.rules))
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    scope = rules
    if a.country:
        scope = [r for r in scope if r["country"] in set(a.country)]
    if a.topic:
        scope = [r for r in scope if set(split(r.get("topics"))) & set(a.topic)]
    if a.unverified_only and not a.ids:
        scope = [r for r in scope if r.get("verification") != "verified"]

    found = checks(scope, today, a.stale_days)
    if a.ids:
        wanted = [i.strip() for i in a.ids.split(",") if i.strip()]
        by_id = {r["id"]: r for r in rules}
        missing = [i for i in wanted if i not in by_id]
        picked = [by_id[i] for i in wanted if i in by_id]
    else:
        missing = []
        size = a.sample or max(20, math.ceil(0.1 * len(scope)))
        picked = sample(scope, size)

    print(f"# Review prep: {a.rules}\n")
    print(f"Date {today}. Scope: {len(scope)} entries"
          + (f" (countries {', '.join(a.country)})" if a.country else "")
          + (f" (topics {', '.join(a.topic)})" if a.topic else "")
          + ". Run `python3 scripts/build.py` too: its warnings are not repeated here.\n")
    labels = {
        "source": "Placeholder sources (check: source)",
        "status": "Status not checked recently (check: status)",
        "dates": "Partial dates to confirm (check: dates)",
        "dupes": "Possible duplicate entries",
    }
    for key, title in labels.items():
        items = found.get(key, [])
        print(f"## {title}: {len(items)}\n")
        for rid, msg in items[:40]:
            print(f"- {rid}: {msg}")
        if len(items) > 40:
            print(f"- … and {len(items) - 40} more")
        print()
    print(f"## Review sample: {len(picked)} entries\n")
    if missing:
        print(f"Not in data/rules.csv: {', '.join(missing)}\n")
    per_entry = defaultdict(list)
    for key in ("source", "dates", "values"):
        for rid, msg in checks(picked, today, a.stale_days).get(key, []):
            per_entry[rid].append(msg.replace("source_url is a portal search, not the document", "placeholder source"))
    print("| id | country | status | links | to check besides the five review checks |")
    print("| --- | --- | --- | --- | --- |")
    for r in picked:
        links = "; ".join(x for x in (r.get("amends"), r.get("revokes")) if x) or "-"
        print(f"| {r['id']} | {r['country']} | {r['status']} | {links} | {'; '.join(per_entry[r['id']]) or '-'} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())

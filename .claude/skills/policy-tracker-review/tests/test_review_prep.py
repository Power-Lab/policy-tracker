"""Tests for review_prep.py on a small synthetic rules file (run: python3 -m pytest .claude/skills/policy-tracker-review/tests)."""

import csv
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review_prep as rp  # noqa: E402

COLS = ["id", "country", "doc_type", "number", "date_signed", "date_in_force", "title_original", "title_english",
        "summary_english", "topics", "amends", "revokes", "status", "status_checked", "source_type", "verification"]


def row(**kw):
    base = {c: "" for c in COLS}
    base.update(country="XX", doc_type="decree", status="in force", status_checked="2026-11-01",
                source_type="document", verification="unverified")
    base.update(kw)
    return base


RULES = [
    row(id="XX-D-2020-1", number="1/2020", date_signed="2020-01-05", title_english="Decree on rooftop solar", summary_english="Credits exports at 65%."),
    row(id="XX-D-2020-1B", number="1/2020", date_signed="2020-01-05", title_english="Decree on rooftop solar power"),  # duplicate
    row(id="XX-R-2021-2", number="2/2021", title_english="Resolution on tariffs"),
    row(id="XX-R-2021-3", number="2/2021", title_english="Resolution on system operator"),  # same meeting, different topic
    row(id="XX-G-2022-4", number="G/4/2022", title_english="Guidelines for green supply"),
    row(id="XX-G-2022-4-REV1", number="G/4/2022", title_english="Guidelines for green supply, revised"),  # revision
    row(id="XX-C-2023-0", number="unnumbered (cabinet)", title_english="Cabinet resolution on EVs"),
    row(id="XX-C-2023-9", number="unnumbered (cabinet)", title_english="Cabinet resolution on EVs and batteries"),
    row(id="XX-D-2019-5", number="5/2019", date_signed="2019", source_type="portal-search", status_checked="2025-01-01", amends="XX-D-2020-1"),
]


def test_checks():
    found = rp.checks(RULES, dt.date(2026, 12, 5), 180)
    dupes = [d[0] for d in found["dupes"]]
    assert dupes == ["XX-D-2020-1, XX-D-2020-1B"]
    assert ("XX-D-2019-5", "source_url is a portal search, not the document") in found["source"]
    assert any(rid == "XX-D-2019-5" and "2025-01-01" in m for rid, m in found["status"])
    assert ("XX-D-2019-5", "date_signed is partial (2019)") in found["dates"]
    assert any(rid == "XX-D-2020-1" and "65%" in m for rid, m in found["values"])


def test_sample_puts_linked_entries_first():
    picked = rp.sample(RULES, 3)
    assert picked[0]["id"] == "XX-D-2019-5" and len(picked) == 3


def test_cli_runs(tmp_path, capsys):
    path = tmp_path / "rules.csv"
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(RULES)
    rp.main(["--rules", str(path), "--today", "2026-12-05", "--sample", "4"])
    out = capsys.readouterr().out
    assert "Possible duplicate entries: 1" in out and "## Review sample: 4 entries" in out

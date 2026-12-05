---
name: policy-tracker-review
description: Review Policy Tracker entries in data/rules.csv against their official texts, using the five checks in docs/REVIEWING.md and the source tiers in docs/SEARCH-PROTOCOL.md. Writes a Markdown review log with suggested edits for a person to submit through the reviewer view. Never edits data/rules.csv or sets verification.
---

# Policy Tracker review

Use this skill in this repository to check `unverified` or `partly verified` entries before a person reviews them. It applies the Power Lab's data and policy review (`power-lab-data-policy-review` in the lab's private powerlab-ai-kit repository) to this tracker's schema and review process. Changes to how reviews work belong in both places.

**What this skill does and does not do**
- It reads entries and their sources, and writes a **review log** with **suggested edits** and the evidence for each.
- It never edits `data/rules.csv`. It never sets `verification`, `reviewed_by`, `reviewed_on` or `status_checked`.
- A person opens the reviewer view (`/review/`), checks the evidence in the log against the official text, and submits the review under their own name. Only that sets an entry to verified (see `docs/REVIEWING.md`).

**Read first, every time:** `docs/REVIEWING.md` (the five checks), `docs/SEARCH-PROTOCOL.md` (source tiers), `data/fields.csv` (field meanings and allowed values) and `data/search/sources.csv` (sources by country, tier and access status).

---

## 1. Ground rules

1. **Review, never edit.** Suggest; don't change data. Don't open review issues or pull requests yourself unless the member asks you to.
2. **Evidence for every suggestion.** Give the source URL, its tier, and the article, page or clause, with the original text quoted and translated.
3. **Never cite a source you did not open in this session.** If the official text cannot be opened, the entry stays unconfirmed. Do not fill gaps from memory or from secondary sources alone.
4. **Respect access limits.** Sources marked `restricted` in `data/search/sources.csv` (bot challenges, HTTP 403) are for a reviewer to check by hand or from inside the country. Don't work around them; list the entry as needing a manual check.
5. **Tier 4 is discovery only.** Law-firm notes, research reports and news can point to a document but cannot confirm a field. Confirmation needs a tier 1–3 source.
6. **This repository is public.** A committed log is published. Quote only public documents. Don't record personal information or unpublished partner material.

---

## 2. Steps

### 2.1 Prepare
From the repository root:

```bash
python3 scripts/build.py
python3 .claude/skills/policy-tracker-review/scripts/review_prep.py [--country ID] [--topic rooftop-solar] [--ids ID-...,ID-...]
```

- **`build.py`** reports validation errors and status warnings, such as a status that contradicts the links.
- **`review_prep.py`** adds what `build.py` doesn't check: placeholder sources (`source_type` = `portal-search`), stale or missing `status_checked`, partial dates, and possible duplicate entries. It then lists a review sample: entries with amend or revoke links first, as in the reviewer view, then the rest spread across countries. For each sampled entry it notes what to check beyond the five checks, such as the numbers its summary states.
- If the member named entries, review those. Otherwise review the sample, which is at least 20 entries or 10% of those in scope.

### 2.2 Check each entry: the five checks from docs/REVIEWING.md
Open the official text, in the language of the binding text (`language`), and check:

| Check | What to confirm | Fields |
| --- | --- | --- |
| **status** | Status matches the official text and any later rules: in force, amended, pending, draft, replaced, revoked or expired. Search forward for later instruments that amend, revoke or override it, by number. | `status` |
| **links** | Each amends / revokes / implements / overrides link is confirmed in the text, usually in the preamble or final provisions. `link_basis` says why (express clause, implied by successor, expired). Note links the text gives but the entry lacks. | `amends`, `revokes`, `implements`, `overrides`, `link_basis` |
| **dates** | Signed and in-force dates are confirmed as full dates (YYYY-MM-DD). The in-force date often differs from the signing date. Convert Buddhist Era years (B.E. − 543). | `date_signed`, `date_in_force` |
| **summary** | The English title and summary are accurate. Every number in the summary (rates, capacities, durations, deadlines) appears in the text. Flag claims the text does not make. | `title_english`, `summary_english`, `title_original` |
| **source** | `source_url` points to the document itself, preferably tier 1 (official gazette or legal database), not a portal search. | `source_url`, `source_type` |

Also note:
- **Secondary sources:** record one independent source (tier 2–3, or tier 4 for discovery) per entry in the log. The tracker has no column for it, so suggest a short note for `notes` if it helps the next reviewer.
- **Possible duplicates and missing instruments:** list instruments found while checking that are not in the tracker (an amending rule, an implementing regulation) under **Possible additions**, with source and tier. Don't add rows.

### 2.3 Write the log
Save it as `reviews/rules.data-policy.<YYYY-MM-DD>.md`, creating `reviews/` if needed. Before committing it, ask the member: this repository is public. If they agree, commit only the log with `git commit -m "review(data-policy): data/rules.csv <scope>"`, on a branch, not `main`.

```markdown
# Review: data/rules.csv (data-policy review, policy-tracker-review)

Run: <YYYY-MM-DD> by <member>, Claude (<model>). Input version: <git commit of data/rules.csv>.
Scope: <entries reviewed and how they were chosen; build.py warnings considered>.
Summary: <n> blocking, <n> should fix, <n> notes. <One or two sentences.>

| ID | Where | Check | Finding | Evidence | Severity | Status |
| --- | --- | --- | --- | --- | --- | --- |
| D1 | ID-PERMEN-ESDM-2018-49 | dates | date_in_force should be <date> | <tier 1 URL>, Art. <n>: "<original>" (<translation>) | Blocking | Open |

## Suggested edits (to enter in the reviewer view)
| Entry | Field | Current | Suggested | Evidence |

## Checks confirmed per entry
| Entry | status | links | dates | summary | source | Secondary source |
(✓ confirmed in the official text · ✗ contradicted, see findings · ? could not confirm, with the reason)

## Needs a manual check
- <entry>: <restricted source or unopenable text, and where to look>

## Possible additions
## Not checked
```

**Severity**
- **Blocking**: a field contradicted by the official text, an unconfirmable link that drives a status, or a summary claim the text does not make.
- **Should fix**: a placeholder source, a partial date, a missing link_basis, or a stale status check.
- **Note**: wording; possible additions.

**Status** is set by the member: Open, Accepted (entered in the reviewer view), or Rejected with a reason.

A row of five ✓ marks in *Checks confirmed per entry* means the reviewer can tick all five checks *after* looking at the evidence themselves. Claude's confirmation is not a review.

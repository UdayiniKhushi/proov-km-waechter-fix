# The Legacy Fix — a ProoV Guided Project, powered by IBM Bob

This repo is the starting point of [The Legacy Fix](https://goproov.com/explore/experience-legacy-fix), a ProoV
challenge. You are fixing **KM-Wächter**, the service that decides when each of Vossberg
Mobility's 6,000 cars needs a service and prints the nightly fleet-health report. It has
hidden bugs, several tests fail, and the code is written in an old style. Your job is to
fix and modernize it — with IBM Bob (or another AI coding agent; another agent works just
as well) doing the heavy lifting while you direct and audit it.

> **Fictional company disclaimer.** Vossberg Mobility and KM-Wächter are invented for
> teaching and are labelled as such in-app. They are not a real company. Industry figures
> referenced in the accompanying brief come from public sources.

## Setup and run

You need `python3`. Install the dependencies into a project-local virtual environment:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Verify the baseline (run from inside this folder, with the venv python):

```
.venv/bin/python -m pytest      # all tests pass
.venv/bin/python verify.py      # acceptance check: 11 of 11
.venv/bin/python analyze.py     # the breakdown-risk report
```

Start **Garage Radar** (the web page) and open http://127.0.0.1:8000 :

```
.venv/bin/python garage_radar.py
```

## Garage Radar (branch `go-wild`)

One page, built on the real service code:

- **Fleet grid:** every valid car, riskiest first, with wear %, risk score (0-100) and the reason.
  Red = due by the 80% rule or high risk. Amber = near the limit or elevated risk. Green = healthy.
  "Early warning" marks cars that the risk score catches before the 80% rule would.
- **What-if slider:** pick a daily km and a look-ahead (7/14/30 days). Odometers are projected,
  then `needs_service` and the risk score are re-run live.
- **Data health:** rows that fail the Honest Data Guard (missing readings, negative or impossible
  values, duplicate or malformed ids) are quarantined with the exact reason and left out of every
  number. The 4 impossible rows in `fleet_history.csv` show up here.
- **Sources:** `fleet_sample.json`, `fleet_history.csv`, or upload your own `.json` / `.csv`.

### Architecture

```
fleet file (.json / .csv)
      |
data_guard.py     validate, quarantine bad rows with reasons
      |
km_wachter.py     wear_percent, needs_service   (15000 km, 80%)
analyze.py        risk model learned from fleet_history.csv (clean rows only)
fleet_report.py   fleet_summary (due count, average wear)
      |
radar.py          cards: status colour, reason, what-if projection
      |
garage_radar.py   FastAPI: /api/sources, /api/fleet, /api/upload, and the page
static/index.html the single page (plain HTML, CSS and JavaScript)
```

The rules (`SERVICE_INTERVAL_KM = 15000`, `WARN_AT_PERCENT = 80`, and `settings.cfg`) are never
changed by the web app. Uploaded files are kept in memory only, for the last upload.

## What's in this repo

- **`TASK.md`** — your mission brief. Read this first; it has every step of the task,
  what NOT to change, and how to hand the work back in.
- **`verify.py`** — your own acceptance check. It does not grade you — it tells you,
  mechanically, whether the job is actually done, so "finished" is something you checked
  rather than something your AI agent told you. Run `python verify.py` before you hand in.
- **`km_wachter.py` / `fleet_report.py`** — the two core modules (their bugs are fixed).
- **`data_guard.py`** — validates fleet records and quarantines bad rows.
- **`radar.py` / `garage_radar.py` / `static/index.html`** — Garage Radar (core, server, page).
- **`config_loader.py` / `fleet_utils.py` / `log_util.py`** — 2013-era helper modules: dated
  style, dead code, and at least one more quiet problem no test catches.
- **`settings.cfg`** — the maintenance rules, read at runtime. The values must not change.
- **`test_*.py`** — the test suite (km_wachter, fleet_report, data_guard, radar).
- **`analyze.py`** — the "make it smarter" capstone: a data-driven breakdown-risk analysis.
- **`fleet_history.csv`** — 120 labelled cars for the analysis step.
- **`NOTES.md`** — write this yourself: what your AI agent got wrong that you caught.

---

This challenge is part of the ProoV project "The Legacy Fix" — https://goproov.com/explore/experience-legacy-fix

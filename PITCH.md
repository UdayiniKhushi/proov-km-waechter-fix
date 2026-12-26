# Garage Radar: pitch

**One line:** it shows a fleet manager which cars need a service now, which are about to break down,
and which rows of their data cannot be trusted, all on one page.

## Who it is for
Fleet managers and workshop owners who run tens to a few thousand vehicles (rental, leasing,
delivery, company cars) and today work from a nightly text report or a spreadsheet. The example
fleet here is fictional (Vossberg Mobility), so treat the figures below as a demonstration, not a
market study.

## What it does
- **Service rule you can trust.** Flags a car once 80% of its 15,000 km service interval is used.
  Two bugs that made this rule silently wrong (wear rounded down to 0%, a missing reading treated
  as "serviced at km 0") are fixed and tested.
- **Honest Data Guard.** Missing, negative, non-numeric, duplicate or impossible rows are
  quarantined with the exact reason and left out of every number. In the 120-car history it
  found 4 impossible rows (they claim more km since service than the car has ever driven).
- **Risk score from the data.** Built only from the factors that separate breakdowns in the
  history: km since service, daily km and load factor. Total mileage and age were tested and
  carry no signal, so they are not used.
- **What-if slider.** Pick a daily km and a look-ahead of 7, 14 or 30 days. Odometers are
  projected and the rule and the score are re-run live. On the history data, 138 km/day for 14 days
  takes the number of due cars from 29 to 49, and 250 km/day for 30 days takes it to 83.

## What it is worth (measured, with limits)
On the 116 clean cars of `fleet_history.csv`, 26 of which later broke down:

| Method | Breakdowns caught | Healthy cars flagged |
|---|---|---|
| 80% rule alone | 17 of 26 | 12 of 90 |
| 80% rule + high risk score | 19 of 26 | 16 of 90 |

Read this honestly: the score adds 2 catches for 4 extra false alarms. It also lets a manager see
**early warnings** (6 cars today, such as VOS-1162 at 74% wear) before the rule would flag them.
These numbers come from the same cars the score was built on and from a small sample, so they show
the idea works, not how it would perform on a new fleet.

Value to a buyer = (breakdowns avoided) x (cost of one roadside breakdown: tow, downtime, hire
car) minus (cost of the extra early services). Plug in your own costs; none are assumed here.
The second, safer saving is time: no more hand-checking a spreadsheet for impossible readings.

## Not yet (honest limits)
- Single user, one uploaded file kept in memory, no login.
- The score is a simple weighted sum, not a tested forecasting model.
- Needs more history, ideally with service dates, before anyone should rely on it for decisions.

## Run it
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python garage_radar.py     # open http://127.0.0.1:8000
```

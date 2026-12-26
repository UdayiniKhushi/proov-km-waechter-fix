# radar.py
"""Garage Radar core: turn validated vehicles into ranked, colour-coded cards.

No web code here. Everything is computed by the real service code:
  data_guard (validation) -> km_wachter (wear, needs_service) -> analyze (risk score)
  -> fleet_report (fleet summary).
"""

from functools import lru_cache
from pathlib import Path

import analyze
import data_guard
from fleet_report import fleet_summary
from km_wachter import SERVICE_INTERVAL_KM, WARN_AT_PERCENT, needs_service, wear_percent

HERE = Path(__file__).resolve().parent
SOURCES = {
    "sample": {"label": "Sample fleet (fleet_sample.json)", "path": HERE / "fleet_sample.json"},
    "history": {"label": "History (fleet_history.csv)", "path": HERE / "fleet_history.csv"},
}

NEAR_WEAR_PCT = WARN_AT_PERCENT - 20   # amber from here, red from WARN_AT_PERCENT
RISK_HIGH = 70                         # red at or above this risk score
RISK_WATCH = 45                        # amber at or above this risk score
FEATURE_LABELS = {
    "km_since_service": "km since last service",
    "avg_daily_km": "daily km",
    "load_factor": "load factor",
}


@lru_cache(maxsize=1)
def get_model() -> analyze.RiskModel:
    """The risk model, trained once on the clean rows of fleet_history.csv."""
    history, _ = analyze.load_history()
    return analyze.fit_risk_model(history)


def default_daily_km() -> int:
    """Typical daily distance in the history (a sensible starting point for the slider)."""
    return round(get_model().mean.get("avg_daily_km", 135))


def load_source(name: str) -> dict:
    """Validate one of the built-in files. Raises KeyError for an unknown source."""
    return data_guard.validate_file(SOURCES[name]["path"])


def _drivers(model: analyze.RiskModel, features: dict) -> str:
    """Name the feature that pushes this car's risk up the most."""
    pushes = {
        name: weight * (features[name] - model.mean[name]) / model.std[name]
        for name, weight in model.weights.items()
        if features.get(name) is not None
    }
    top = max(pushes, key=pushes.get)
    return FEATURE_LABELS.get(top, top)


def _project(vehicle: dict, daily_km: float, horizon_days: int) -> dict:
    """The car as it will be after horizon_days at daily_km per day (0 days = as recorded)."""
    return {
        "id": vehicle["id"],
        "odometer": vehicle["odometer"] + daily_km * horizon_days,
        "last_service_km": vehicle["last_service_km"],
    }


def build_card(vehicle: dict, model: analyze.RiskModel, daily_km: float, horizon_days: int) -> dict:
    """One car's wear, risk, colour and the reason for it."""
    car = _project(vehicle, daily_km, horizon_days)
    km_since = car["odometer"] - car["last_service_km"]
    wear = wear_percent(km_since, SERVICE_INTERVAL_KM)
    due = needs_service(car)

    features = {
        "km_since_service": km_since,
        "avg_daily_km": daily_km if horizon_days else vehicle.get("avg_daily_km"),
        "load_factor": vehicle.get("load_factor"),
    }
    risk = analyze.risk_score(model, features)
    assumed = [FEATURE_LABELS[n] for n in model.weights if features.get(n) is None]

    if due or risk >= RISK_HIGH:
        status = "red"
    elif wear >= NEAR_WEAR_PCT or risk >= RISK_WATCH:
        status = "amber"
    else:
        status = "green"

    if due:
        reason = f"Due: {wear:.0f}% of the {SERVICE_INTERVAL_KM:,} km interval used (flag at {WARN_AT_PERCENT}%)"
    elif wear >= NEAR_WEAR_PCT:
        reason = f"Nearly due: {wear:.0f}% used, the rule flags it at {WARN_AT_PERCENT}%"
    else:
        reason = f"{wear:.0f}% of the interval used"
    early_warning = risk >= RISK_HIGH and not due
    if early_warning:
        reason += f". Early warning: risk {risk:.0f}, mainly {_drivers(model, features)}"
    elif risk >= RISK_WATCH:
        reason += f". Risk {risk:.0f}, mainly {_drivers(model, features)}"
    return {
        "id": vehicle["id"],
        "odometer": round(car["odometer"]),
        "km_since_service": round(km_since),
        "wear_percent": round(wear, 1),
        "risk": round(risk, 1),
        "due": due,
        "early_warning": early_warning,
        "status": status,
        "reason": reason,
        "assumed": assumed,
    }


def fleet_view(report: dict, daily_km: float = 0, horizon_days: int = 0) -> dict:
    """Everything the page needs: ranked cards, quarantined rows and a summary."""
    model = get_model()
    vehicles = report["valid_vehicles"]
    cards = [build_card(v, model, daily_km, horizon_days) for v in vehicles]
    cards.sort(key=lambda c: (c["risk"], c["wear_percent"]), reverse=True)

    # Say once, for the whole dataset, what every car is missing; only odd ones out get a note.
    common = set.intersection(*(set(c["assumed"]) for c in cards)) if cards else set()
    for card in cards:
        extra = [name for name in card["assumed"] if name not in common]
        if extra:
            card["reason"] += f" (assumed fleet-average {', '.join(extra)})"
    notes = []
    if common:
        names = " and ".join(name for name in FEATURE_LABELS.values() if name in common)
        notes.append(f"This data has no {names}, so every car is scored with the fleet average for it.")

    summary = {"valid": len(cards), "quarantined": len(report["quarantined_vehicles"])}
    if vehicles:
        projected = [_project(v, daily_km, horizon_days) for v in vehicles]
        stats = fleet_summary(projected)
        summary.update(due=stats["due"], average_wear=round(stats["average_wear"], 1))
    else:
        summary.update(due=0, average_wear=0.0)
    summary["red"] = sum(c["status"] == "red" for c in cards)
    summary["amber"] = sum(c["status"] == "amber" for c in cards)
    summary["green"] = sum(c["status"] == "green" for c in cards)
    summary["early_warnings"] = sum(c["early_warning"] for c in cards)

    return {
        "summary": summary,
        "cards": cards,
        "quarantined": report["quarantined_vehicles"],
        "rules": {"interval_km": SERVICE_INTERVAL_KM, "warn_at_percent": WARN_AT_PERCENT},
        "model": {FEATURE_LABELS.get(k, k): round(v, 2) for k, v in model.weights.items()},
        "notes": notes,
        "daily_km": daily_km,
        "horizon_days": horizon_days,
    }

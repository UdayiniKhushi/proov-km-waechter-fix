# data_guard.py
"""Honest Data Guard: check fleet records before any wear or risk calculation.

Bad or impossible rows are quarantined with human-readable reasons instead of being
silently averaged in. Accepts the JSON shape of fleet_sample.json and the CSV shape of
fleet_history.csv.
"""

import csv
import io
import json
import math
import re
from pathlib import Path

ID_PATTERN = re.compile(r"^VOS-\d{4}$")

# CSV column names -> the names used inside the service.
ALIASES = {"car_id": "id", "odometer_km": "odometer"}
OPTIONAL_NUMBERS = ("avg_daily_km", "load_factor", "age_years")


def _is_blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _number(value, label: str, reasons: list[str]) -> float | None:
    """Return value as a finite number, or None after recording why it is not one."""
    if isinstance(value, bool):
        reasons.append(f"{label} is not a number ({value!r})")
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        reasons.append(f"{label} is not a number ({value!r})")
        return None
    if not math.isfinite(number):
        reasons.append(f"{label} is not a finite number ({value!r})")
        return None
    return number


def _clean(number: float) -> int | float:
    """Show whole numbers as ints (14900, not 14900.0)."""
    return int(number) if number == int(number) else number


def _check_record(record, seen_ids: dict[str, int]) -> tuple[dict | None, list[str]]:
    """Return (vehicle, reasons). The vehicle is None when there is any reason."""
    if not isinstance(record, dict):
        return None, ["row is not a record (expected an object with fields)"]

    record = {ALIASES.get(key, key): value for key, value in record.items()}
    reasons: list[str] = []

    # --- id ---
    car_id = record.get("id")
    if _is_blank(car_id) or not isinstance(car_id, str):
        reasons.append("id is missing")
    elif not ID_PATTERN.match(car_id):
        reasons.append(f"id {car_id!r} is malformed (expected something like VOS-1234)")
    elif car_id in seen_ids:
        reasons.append(f"duplicate id (already accepted from row {seen_ids[car_id]})")

    # --- odometer ---
    odometer = None
    if _is_blank(record.get("odometer")):
        reasons.append("odometer reading is missing")
    else:
        odometer = _number(record["odometer"], "odometer", reasons)
        if odometer is not None and odometer < 0:
            reasons.append(f"odometer is negative ({_clean(odometer)})")
            odometer = None

    # --- last service: either last_service_km, or km_since_service (as in the history CSV) ---
    last = None
    km_since = None
    if not _is_blank(record.get("last_service_km")):
        last = _number(record["last_service_km"], "last_service_km", reasons)
        if last is not None and last < 0:
            reasons.append(f"last_service_km is negative ({_clean(last)})")
            last = None
        if last is not None and odometer is not None:
            if last > odometer:
                reasons.append(
                    f"last_service_km ({_clean(last)}) is greater than the odometer ({_clean(odometer)})"
                )
                last = None
            else:
                km_since = odometer - last
    elif not _is_blank(record.get("km_since_service")):
        km_since = _number(record["km_since_service"], "km_since_service", reasons)
        if km_since is not None and km_since < 0:
            reasons.append(f"km_since_service is negative ({_clean(km_since)})")
            km_since = None
        if km_since is not None and odometer is not None:
            if km_since > odometer:
                reasons.append(
                    f"km_since_service ({_clean(km_since)}) is greater than the odometer "
                    f"({_clean(odometer)}): a car cannot drive more since its last service than in total"
                )
                km_since = None
            else:
                last = odometer - km_since
    else:
        reasons.append("no last-service reading (last_service_km is missing)")

    # --- optional fields used by the risk score ---
    optional: dict[str, int | float | None] = {}
    for name in OPTIONAL_NUMBERS:
        if _is_blank(record.get(name)):
            optional[name] = None
            continue
        value = _number(record[name], name, reasons)
        if value is not None and value < 0:
            reasons.append(f"{name} is negative ({_clean(value)})")
            value = None
        optional[name] = None if value is None else _clean(value)

    broke_down = record.get("broke_down")
    if not _is_blank(broke_down):
        flag = _number(broke_down, "broke_down", reasons)
        if flag is not None and flag not in (0, 1):
            reasons.append(f"broke_down must be 0 or 1 (got {_clean(flag)})")
        broke_down = None if flag is None else int(flag)
    else:
        broke_down = None

    if reasons:
        return None, reasons

    vehicle = {
        "id": car_id,
        "odometer": _clean(odometer),
        "last_service_km": _clean(last),
        "km_since_service": _clean(km_since),
        **optional,
        "broke_down": broke_down,
    }
    return vehicle, []


def validate_records(records: list) -> dict:
    """Split records into valid_vehicles and quarantined_vehicles (with reasons)."""
    valid_vehicles: list[dict] = []
    quarantined_vehicles: list[dict] = []
    seen_ids: dict[str, int] = {}
    for row, record in enumerate(records, start=1):
        vehicle, reasons = _check_record(record, seen_ids)
        if vehicle is not None:
            seen_ids[vehicle["id"]] = row
            valid_vehicles.append(vehicle)
        else:
            raw_id = record.get("id", record.get("car_id")) if isinstance(record, dict) else None
            quarantined_vehicles.append({
                "row": row,
                "id": raw_id if isinstance(raw_id, str) and raw_id else None,
                "record": record,
                "reasons": reasons,
            })
    return {"valid_vehicles": valid_vehicles, "quarantined_vehicles": quarantined_vehicles}


def parse_text(text: str, kind: str) -> list:
    """Turn JSON or CSV text into a list of raw records. kind is 'json' or 'csv'."""
    if kind == "json":
        data = json.loads(text)
        if not isinstance(data, list):
            raise ValueError("JSON fleet file must be a list of vehicles")
        return data
    if kind == "csv":
        return list(csv.DictReader(io.StringIO(text)))
    raise ValueError(f"unsupported file type {kind!r} (use .json or .csv)")


def validate_text(text: str, kind: str) -> dict:
    """Parse JSON/CSV text and validate it."""
    return validate_records(parse_text(text, kind))


def validate_file(path: str | Path) -> dict:
    """Read a .json or .csv fleet file and validate it."""
    path = Path(path)
    return validate_text(path.read_text(encoding="utf-8-sig"), path.suffix.lower().lstrip("."))

# test_data_guard.py
from pathlib import Path

import data_guard
from km_wachter import needs_service

HERE = Path(__file__).resolve().parent
GOOD = {"id": "VOS-4471", "odometer": 14900, "last_service_km": 0}


def reasons_for(record: dict, *others: dict) -> list[str]:
    """Validate record (after any 'others') and return the reasons it was quarantined."""
    result = data_guard.validate_records([*others, record])
    return result["quarantined_vehicles"][-1]["reasons"] if result["quarantined_vehicles"] else []


def test_good_record_is_valid():
    result = data_guard.validate_records([GOOD])
    assert result["quarantined_vehicles"] == []
    assert result["valid_vehicles"][0]["id"] == "VOS-4471"
    assert result["valid_vehicles"][0]["km_since_service"] == 14900


def test_missing_reading_is_quarantined():
    result = data_guard.validate_records([{"id": "VOS-7788", "odometer": 92000}])
    assert result["valid_vehicles"] == []
    (bad,) = result["quarantined_vehicles"]
    assert bad["id"] == "VOS-7788"
    assert any("last-service reading" in r for r in bad["reasons"])


def test_negative_odometer_is_quarantined():
    reasons = reasons_for({"id": "VOS-1111", "odometer": -5, "last_service_km": 0})
    assert any("odometer is negative" in r for r in reasons)


def test_last_service_above_odometer_is_quarantined():
    reasons = reasons_for({"id": "VOS-1111", "odometer": 1000, "last_service_km": 5000})
    assert any("greater than the odometer" in r for r in reasons)


def test_non_numeric_values_are_quarantined():
    reasons = reasons_for({"id": "VOS-1111", "odometer": "lots", "last_service_km": 0})
    assert any("odometer is not a number" in r for r in reasons)
    reasons = reasons_for({"id": "VOS-1111", "odometer": 100, "last_service_km": None, "km_since_service": "n/a"})
    assert any("km_since_service is not a number" in r for r in reasons)


def test_malformed_and_missing_ids_are_quarantined():
    assert any("malformed" in r for r in reasons_for({"id": "car 7", "odometer": 10, "last_service_km": 0}))
    assert any("id is missing" in r for r in reasons_for({"odometer": 10, "last_service_km": 0}))


def test_duplicate_id_is_quarantined_but_first_is_kept():
    result = data_guard.validate_records([GOOD, dict(GOOD, odometer=15100)])
    assert [v["id"] for v in result["valid_vehicles"]] == ["VOS-4471"]
    assert any("duplicate id" in r for r in result["quarantined_vehicles"][0]["reasons"])


def test_one_bad_row_does_not_sink_the_rest():
    result = data_guard.validate_records([GOOD, "not a record", {"id": "VOS-2210", "odometer": 48400, "last_service_km": 45000}])
    assert len(result["valid_vehicles"]) == 2
    assert result["quarantined_vehicles"][0]["row"] == 2


def test_sample_file_quarantines_only_the_missing_reading():
    result = data_guard.validate_file(HERE / "fleet_sample.json")
    assert [q["id"] for q in result["quarantined_vehicles"]] == ["VOS-7788"]
    assert len(result["valid_vehicles"]) == 4


def test_history_file_quarantines_the_four_impossible_rows():
    result = data_guard.validate_file(HERE / "fleet_history.csv")
    assert sorted(q["id"] for q in result["quarantined_vehicles"]) == ["VOS-1032", "VOS-1130", "VOS-1479", "VOS-1633"]
    assert len(result["valid_vehicles"]) == 116
    assert all("greater than the odometer" in q["reasons"][0] for q in result["quarantined_vehicles"])


def test_valid_vehicles_flow_into_needs_service():
    result = data_guard.validate_file(HERE / "fleet_sample.json")
    due = [v["id"] for v in result["valid_vehicles"] if needs_service(v)]
    assert due == ["VOS-4471", "VOS-1902", "VOS-6605"]

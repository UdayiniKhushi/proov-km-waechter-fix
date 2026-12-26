# test_radar.py
import json

from fastapi.testclient import TestClient

import garage_radar
import radar
from km_wachter import SERVICE_INTERVAL_KM, WARN_AT_PERCENT, needs_service

client = TestClient(garage_radar.app)


def view(source="sample", daily_km=0, horizon_days=0):
    return radar.fleet_view(radar.load_source(source), daily_km, horizon_days)


def test_rules_are_the_real_ones():
    assert (SERVICE_INTERVAL_KM, WARN_AT_PERCENT) == (15000, 80)
    assert view()["rules"] == {"interval_km": 15000, "warn_at_percent": 80}


def test_sample_fleet_ranks_cars_and_leaves_out_the_missing_reading():
    result = view()
    ids = [c["id"] for c in result["cards"]]
    assert "VOS-7788" not in ids
    assert [q["id"] for q in result["quarantined"]] == ["VOS-7788"]
    assert result["summary"]["due"] == 3
    risks = [c["risk"] for c in result["cards"]]
    assert risks == sorted(risks, reverse=True)


def test_cards_agree_with_needs_service():
    for card in view("history")["cards"]:
        car = {"odometer": card["odometer"], "last_service_km": card["odometer"] - card["km_since_service"]}
        assert card["due"] == needs_service(car)
        assert card["status"] == "red" or not card["due"]


def test_history_quarantines_the_four_impossible_rows():
    result = view("history")
    assert result["summary"]["valid"] == 116
    assert result["summary"]["quarantined"] == 4


def test_what_if_more_daily_km_never_lowers_wear():
    today = {c["id"]: c for c in view("history")["cards"]}
    later = {c["id"]: c for c in view("history", daily_km=200, horizon_days=30)["cards"]}
    assert all(later[i]["wear_percent"] >= today[i]["wear_percent"] for i in today)
    assert view("history", 200, 30)["summary"]["due"] > view("history")["summary"]["due"]


def test_zero_daily_km_changes_nothing_about_wear():
    today = {c["id"]: c["wear_percent"] for c in view("history")["cards"]}
    flat = {c["id"]: c["wear_percent"] for c in view("history", daily_km=0, horizon_days=30)["cards"]}
    assert today == flat


def test_early_warning_means_high_risk_but_not_yet_due():
    early = [c for c in view("history")["cards"] if c["early_warning"]]
    assert early and all(not c["due"] and c["risk"] >= radar.RISK_HIGH for c in early)


def test_api_serves_page_sources_and_fleet():
    assert "Garage Radar" in client.get("/").text
    assert {s["id"] for s in client.get("/api/sources").json()["sources"]} >= {"sample", "history"}
    data = client.get("/api/fleet", params={"source": "history", "daily_km": 150, "horizon_days": 14}).json()
    assert data["summary"]["quarantined"] == 4 and data["horizon_days"] == 14


def test_api_rejects_unknown_source_and_bad_numbers():
    assert client.get("/api/fleet", params={"source": "nope"}).status_code == 404
    assert client.get("/api/fleet", params={"daily_km": -5}).status_code == 422


def test_api_upload_runs_through_the_data_guard():
    rows = [
        {"id": "VOS-1000", "odometer": 9000, "last_service_km": 0},
        {"id": "VOS-1001", "odometer": -3, "last_service_km": 0},
    ]
    assert client.post("/api/upload", params={"name": "mine.json"}, content=json.dumps(rows)).status_code == 200
    data = client.get("/api/fleet", params={"source": "upload"}).json()
    assert data["summary"]["valid"] == 1
    assert "odometer is negative" in data["quarantined"][0]["reasons"][0]


def test_api_upload_rejects_garbage():
    assert client.post("/api/upload", params={"name": "x.json"}, content="not json").status_code == 400
    assert client.post("/api/upload", params={"name": "x.txt"}, content="a").status_code == 400


def test_missing_features_are_explained_once_for_the_whole_dataset():
    sample = view("sample")
    assert sample["notes"] == ["This data has no daily km and load factor, so every car is scored with the fleet average for it."]
    assert all("assumed" not in c["reason"] for c in sample["cards"])
    # With a look-ahead the slider supplies daily km, so only load factor is still assumed.
    assert "daily km" not in view("sample", 138, 14)["notes"][0]
    assert view("history")["notes"] == []

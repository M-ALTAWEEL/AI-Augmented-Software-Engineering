import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_create_and_list_habit():
    r = client.post("/habits", json={"name": "Read 20 minutes"})
    assert r.status_code == 200
    hid = r.json()["id"]
    r2 = client.get("/habits")
    assert r2.status_code == 200
    assert any(h["id"] == hid for h in r2.json())


def test_checkin_flow():
    hid = client.post("/habits", json={"name": "Stretch"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 200
    r2 = client.get(f"/habits/{hid}/checkins")
    assert r2.json() == ["2026-09-22"]


def test_checkin_unknown_habit_404():
    r = client.post("/habits/99999/checkin", json={"day": "2026-09-22"})
    assert r.status_code == 404


# --- validation ---------------------------------------------------------------------


def test_empty_habit_name_rejected():
    r = client.post("/habits", json={"name": ""})
    assert r.status_code == 422


def test_whitespace_habit_name_rejected():
    r = client.post("/habits", json={"name": "   "})
    assert r.status_code == 422
    assert "name must not be empty" in r.text


def test_malformed_day_rejected():
    hid = client.post("/habits", json={"name": "Walk"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "yesterday"})
    assert r.status_code == 422
    assert "YYYY-MM-DD" in r.text


def test_impossible_date_rejected():
    hid = client.post("/habits", json={"name": "Walk"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": "2026-02-30"})
    assert r.status_code == 422


@pytest.mark.parametrize("day", ["20260922", "2026-W39-2", "2026-9-22", " 2026-09-22"])
def test_non_canonical_day_formats_rejected(day):
    hid = client.post("/habits", json={"name": "Walk"}).json()["id"]
    r = client.post(f"/habits/{hid}/checkin", json={"day": day})
    assert r.status_code == 422


def test_habit_name_is_trimmed():
    r = client.post("/habits", json={"name": "  Read  "})
    assert r.status_code == 200
    assert r.json()["name"] == "Read"


def test_overlong_habit_name_rejected():
    r = client.post("/habits", json={"name": "x" * 101})
    assert r.status_code == 422
    assert "at most 100" in r.text

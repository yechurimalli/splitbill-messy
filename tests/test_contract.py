import os

from fastapi.testclient import TestClient

from app.config import currency_label, database_path
from app.currency_utils import as_money, is_valid_amount, round_rupees, to_float
import app.demo as demo
from app.main import create_app
from app.notifications import format_summary


def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "contract.db"))
    return TestClient(create_app())


def test_settlement_uses_whole_rupees_in_participant_order(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    created = api.post(
        "/groups",
        json={"name": "Dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    group_id = created.json()["id"]

    expense = api.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "dinner",
        },
    )
    settlement = api.get(f"/groups/{group_id}/settlement")

    assert created.status_code == 201
    assert expense.status_code == 201
    assert settlement.status_code == 200
    assert settlement.json() == {
        "transfers": [
            {"from": "Dev", "to": "Asha", "amount": "34.00"},
            {"from": "Rhea", "to": "Asha", "amount": "33.00"},
        ]
    }


def test_apostrophe_and_description_are_preserved(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    created = api.post(
        "/groups",
        json={"name": "Trip", "participants": ["O'Brien", "Dev"]},
    )
    group_id = created.json()["id"]
    expense = api.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "O'Brien",
            "amount": "20.00",
            "description": "O'Brien's cab",
        },
    )

    assert created.status_code == 201
    assert created.json()["participants"] == ["O'Brien", "Dev"]
    assert expense.status_code == 201
    assert expense.json()["description"] == "O'Brien's cab"


def test_missing_group_is_not_found(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    assert api.get("/groups/999/settlement").status_code == 404
    assert api.post("/groups/999/expenses", json={}).status_code == 404


def test_blank_names_and_unknown_people_are_rejected(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    assert api.post("/groups", json={"name": " ", "participants": ["A"]}).status_code == 400
    assert api.post("/groups", json={"name": "Trip", "participants": [" "]}).status_code == 400

    created = api.post("/groups", json={"name": "Trip", "participants": ["Asha"]})
    group_id = created.json()["id"]
    assert api.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Unknown", "amount": "10.00", "description": "cab"},
    ).status_code == 400


def test_bad_amount_is_rejected(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    created = api.post("/groups", json={"name": "Trip", "participants": ["Asha"]})
    group_id = created.json()["id"]

    for amount in (None, 10, "10", "10.0", "-10.00", "0.00", "abc"):
        response = api.post(
            f"/groups/{group_id}/expenses",
            json={"payer": "Asha", "amount": amount, "description": "cab"},
        )
        assert response.status_code == 400


def test_null_or_empty_participants_are_rejected(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    created = api.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]

    assert api.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "cab", "participants": None},
    ).status_code == 400
    assert api.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "cab", "participants": []},
    ).status_code == 400


def test_paying_only_for_self_creates_no_transfer(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    created = api.post("/groups", json={"name": "Solo", "participants": ["Asha"]})
    group_id = created.json()["id"]
    api.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "lunch"},
    )

    settlement = api.get(f"/groups/{group_id}/settlement")
    assert settlement.json() == {"transfers": []}


def test_read_group_summary_and_config(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    created = api.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    group_id = created.json()["id"]

    assert api.get(f"/groups/{group_id}").json()["participants"] == ["Dev", "Rhea", "Asha"]
    api.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "100.00", "description": "dinner"},
    )
    assert api.get(f"/groups/{group_id}/summary").status_code == 200

    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "config.db"))
    assert currency_label() == "INR"
    assert database_path() == os.path.join(tmp_path, "config.db")


def test_currency_helpers_and_summary_format(tmp_path, monkeypatch):
    assert is_valid_amount("100.00")
    assert not is_valid_amount("100")
    assert to_float("12.50") == 12.5
    assert round_rupees("12.50") == 12.5
    assert as_money("34.00") == "34.00"
    assert format_summary("Trip", []) == "Trip is settled"
    assert "Asha" in format_summary(
        "Trip",
        [{"from": "Dev", "to": "Asha", "amount": "34.00"}],
    )


def test_demo_loads_expected_settlement(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "demo.db"))
    demo.main()


def test_missing_description_and_unknown_participant_are_rejected(tmp_path, monkeypatch):
    api = client(tmp_path, monkeypatch)
    created = api.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]

    assert api.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00"},
    ).status_code == 400
    assert api.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "cab", "participants": ["Unknown"]},
    ).status_code == 400

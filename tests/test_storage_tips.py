from copy import deepcopy
from datetime import date
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.foodkeeper import router
from services.storage_tips import validate_catalogue


CATALOGUE = json.loads(
    (Path(__file__).resolve().parents[1] / "data" / "storage_tips.json").read_text(encoding="utf-8")
)
client_app = FastAPI()
client_app.include_router(router, prefix="/foodkeeper")
client = TestClient(client_app)


def test_exact_supported_food_returns_typed_cited_tips():
    response = client.get("/foodkeeper/storage-tips", params={"name": " Blueberries "})
    assert response.status_code == 200
    body = response.json()
    assert body["matched_food"] == "Blueberries"
    assert len(body["tips"]) == 2
    assert {tip["storage_zone"] for tip in body["tips"]} == {"fridge", "freezer"}
    assert all(tip["advice_type"] == "storage_quality" for tip in body["tips"])
    assert all(tip["source_name"] and tip["source_url"].startswith("https://") for tip in body["tips"])
    assert all(tip["last_reviewed"] == "2026-12-02" for tip in body["tips"])


def test_unsupported_or_ambiguous_names_return_no_tip():
    for name in ("blueberry yogurt", "organic blueberries", "mystery produce"):
        response = client.get("/foodkeeper/storage-tips", params={"name": name})
        assert response.status_code == 200
        assert response.json()["matched_food"] is None
        assert response.json()["tips"] == []
    assert client.get("/foodkeeper/storage-tips", params={"name": ""}).status_code == 422


def test_catalogue_drops_stale_entries_and_entries_without_valid_sources():
    catalogue = deepcopy(CATALOGUE)
    catalogue["tips"][0]["last_reviewed"] = "2024-01-01"
    catalogue["tips"][1].pop("source_url")
    catalogue["tips"][2]["source_url"] = "javascript:alert(1)"

    validated = validate_catalogue(catalogue, today=date(2026, 12, 2))
    ids = {tip["id"] for tip in validated["tips"]}
    assert "blueberries-fridge-unwashed" not in ids
    assert "blueberries-freezer-package" not in ids
    assert "leafy-greens-fridge-rinse" not in ids
    assert ids


def test_catalogue_rejects_future_review_dates():
    catalogue = deepcopy(CATALOGUE)
    catalogue["tips"][0]["last_reviewed"] = "2027-01-01"
    validated = validate_catalogue(catalogue, today=date(2026, 12, 2))
    assert "blueberries-fridge-unwashed" not in {tip["id"] for tip in validated["tips"]}

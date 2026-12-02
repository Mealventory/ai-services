"""Versioned, source-backed storage-quality coaching tips."""

from datetime import date
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlparse

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "storage_tips.json"
STORAGE_ZONES = {"pantry", "fridge", "freezer"}


def _normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    return " ".join(re.findall(r"[\w'-]+", normalized))


def _valid_https_source(value) -> bool:
    if not isinstance(value, str):
        return False
    try:
        parsed = urlparse(value)
        return parsed.scheme == "https" and bool(parsed.hostname)
    except ValueError:
        return False


def validate_catalogue(document: dict, today: date | None = None) -> dict:
    """Return only well-formed, sourced, recently reviewed entries.

    Invalid or stale entries are excluded individually, so one old tip cannot
    disable the rest of the catalogue. Top-level catalogue errors fail closed.
    """
    if not isinstance(document, dict):
        raise ValueError("Storage tip catalogue must be an object")
    version = document.get("catalogue_version")
    maximum_age = document.get("max_review_age_days")
    entries = document.get("tips")
    if (not isinstance(version, str) or not version.strip()
            or not isinstance(maximum_age, int) or maximum_age < 1
            or not isinstance(entries, list)):
        raise ValueError("Storage tip catalogue metadata is invalid")

    today = today or date.today()
    valid = []
    required = {"id", "food", "aliases", "storage_zone", "tip", "source_name", "source_url", "last_reviewed"}
    for entry in entries:
        if not isinstance(entry, dict) or not required.issubset(entry):
            continue
        if (not all(isinstance(entry.get(key), str) and entry[key].strip()
                    for key in ("id", "food", "tip", "source_name"))
                or entry.get("storage_zone") not in STORAGE_ZONES
                or not isinstance(entry.get("aliases"), list)
                or not entry["aliases"]
                or not all(isinstance(alias, str) and alias.strip() for alias in entry["aliases"])
                or not _valid_https_source(entry.get("source_url"))):
            continue
        try:
            reviewed = date.fromisoformat(entry["last_reviewed"])
        except (TypeError, ValueError):
            continue
        age = (today - reviewed).days
        if age < 0 or age > maximum_age:
            continue
        valid.append({**entry, "last_reviewed": reviewed.isoformat()})
    return {"catalogue_version": version, "tips": valid}


@lru_cache(maxsize=1)
def _raw_catalogue() -> dict:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def get_storage_tips(name: str, today: date | None = None) -> dict:
    """Match only exact normalized aliases; ambiguous/unknown names return none."""
    catalogue = validate_catalogue(_raw_catalogue(), today=today)
    query = _normalize(name)
    matches = [entry for entry in catalogue["tips"]
               if query and query in {_normalize(alias) for alias in entry["aliases"]}]
    # Distinct aliases may identify more than one food. Do not guess in that case.
    foods = {entry["food"] for entry in matches}
    if len(foods) != 1:
        return {"catalogue_version": catalogue["catalogue_version"], "matched_food": None, "tips": []}
    unique = {}
    for entry in matches:
        unique.setdefault(entry["id"], {
            "id": entry["id"],
            "storage_zone": entry["storage_zone"],
            "tip": entry["tip"],
            "caveat": entry.get("caveat"),
            "source_name": entry["source_name"],
            "source_url": entry["source_url"],
            "last_reviewed": entry["last_reviewed"],
        })
    return {
        "catalogue_version": catalogue["catalogue_version"],
        "matched_food": next(iter(foods)),
        "tips": list(unique.values())[:2],
    }

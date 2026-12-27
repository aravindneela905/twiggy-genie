"""Validation helpers for the original contest catalog files."""

import csv
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

EXPECTED_RESTAURANTS = 120
EXPECTED_DISHES = 3000
EXPECTED_CITY_COUNT = 6
DIETARY_VALUES = {"veg", "egg", "nonveg"}
RESTAURANT_FIELDS = {
    "id", "name", "city", "cuisine", "description", "lat", "lng", "rating",
    "open_hours", "is_open", "price_band",
}
DISH_FIELDS = {
    "id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level",
    "allergens", "price", "prep_minutes", "rating",
}


@dataclass
class ValidationResult:
    restaurants: list[dict[str, Any]] = field(default_factory=list)
    dishes: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _load_json(path: Path, errors: list[str]) -> list[dict[str, Any]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        errors.append(f"Missing required file: {path.name}")
        return []
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"Could not read {path.name}: {type(exc).__name__}: {exc}")
        return []
    if not isinstance(value, list):
        errors.append(f"{path.name} must contain a JSON array.")
        return []
    for index, row in enumerate(value):
        if not isinstance(row, dict):
            errors.append(f"{path.name} record {index + 1} must be an object.")
    return [row for row in value if isinstance(row, dict)]


def _read_csv(path: Path, errors: list[str]) -> list[dict[str, str]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                errors.append(f"{path.name} has no header row.")
                return []
            return [dict(row) for row in reader]
    except FileNotFoundError:
        errors.append(f"Missing required file: {path.name}")
    except (OSError, UnicodeError, csv.Error) as exc:
        errors.append(f"Could not read {path.name}: {type(exc).__name__}: {exc}")
    return []


def _is_number(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _csv_value(field_name: str, value: str) -> Any:
    if field_name in {"is_open", "jain_friendly"}:
        normalized = value.strip().lower()
        if normalized not in {"true", "false"}:
            raise ValueError("expected true or false")
        return normalized == "true"
    if field_name in {"lat", "lng", "rating", "price"}:
        return Decimal(value.strip())
    if field_name in {"price_band", "spice_level", "prep_minutes"}:
        return int(value.strip())
    if field_name == "allergens":
        if not value.strip():
            return []
        # The supplied CSV represents allergen arrays as semicolon-delimited text.
        return [item.strip() for item in value.split(";") if item.strip()]
    return value


def _json_value(field_name: str, value: Any) -> Any:
    if field_name in {"lat", "lng", "rating", "price"}:
        return Decimal(str(value))
    return value


def _compare_csv(json_rows: list[dict[str, Any]], csv_rows: list[dict[str, str]], fields: set[str], filename: str, errors: list[str]) -> None:
    if not csv_rows:
        return
    headers = set(csv_rows[0])
    missing_headers = fields - headers
    if missing_headers:
        errors.append(f"{filename} missing columns: {', '.join(sorted(missing_headers))}")
        return
    by_id: dict[str, dict[str, str]] = {}
    for index, row in enumerate(csv_rows, 1):
        identifier = row.get("id", "")
        if identifier in by_id:
            errors.append(f"{filename} duplicate ID {identifier!r} at row {index}.")
        by_id[identifier] = row
    json_by_id = {str(row.get("id", "")): row for row in json_rows}
    if set(by_id) != set(json_by_id):
        errors.append(f"{filename} IDs do not match the corresponding JSON file.")
    for identifier in sorted(set(by_id) & set(json_by_id)):
        csv_row, json_row = by_id[identifier], json_by_id[identifier]
        for key in fields:
            try:
                left, right = _csv_value(key, csv_row[key]), _json_value(key, json_row.get(key))
            except (ValueError, InvalidOperation, json.JSONDecodeError, TypeError, AttributeError) as exc:
                errors.append(f"{filename} record {identifier} has invalid {key}: {exc}")
                continue
            if left != right:
                errors.append(f"{filename} record {identifier} field {key} differs from JSON.")


def validate_dataset(data_dir: Path) -> ValidationResult:
    """Validate source files and return records usable by the importer."""
    result = ValidationResult()
    for required in ("README.md", "restaurants.json", "restaurants.csv", "dishes.json", "dishes.csv", "intents.json"):
        if not (data_dir / required).is_file():
            result.errors.append(f"Missing required file: {required}")
    result.restaurants = _load_json(data_dir / "restaurants.json", result.errors)
    result.dishes = _load_json(data_dir / "dishes.json", result.errors)
    intents = _load_json(data_dir / "intents.json", result.errors)

    for label, rows, expected in (("restaurants", result.restaurants, EXPECTED_RESTAURANTS), ("dishes", result.dishes, EXPECTED_DISHES), ("intents", intents, 40)):
        if len(rows) != expected:
            result.errors.append(f"Expected {expected} {label}; found {len(rows)}.")

    _compare_csv(result.restaurants, _read_csv(data_dir / "restaurants.csv", result.errors), RESTAURANT_FIELDS, "restaurants.csv", result.errors)
    _compare_csv(result.dishes, _read_csv(data_dir / "dishes.csv", result.errors), DISH_FIELDS, "dishes.csv", result.errors)

    restaurant_ids: set[str] = set()
    cities: set[str] = set()
    for index, row in enumerate(result.restaurants, 1):
        identifier = row.get("id")
        label = identifier if isinstance(identifier, str) else f"row {index}"
        missing = RESTAURANT_FIELDS - row.keys()
        if missing:
            result.errors.append(f"Restaurant {label}: missing fields {', '.join(sorted(missing))}.")
        if not isinstance(identifier, str) or not re.fullmatch(r"R\d{3}", identifier):
            result.errors.append(f"Restaurant {label}: ID must match R followed by three digits.")
        elif identifier in restaurant_ids:
            result.errors.append(f"Duplicate restaurant ID: {identifier}.")
        else:
            restaurant_ids.add(identifier)
        for key in ("name", "city", "cuisine", "description", "open_hours"):
            if key in row and not isinstance(row[key], str):
                result.errors.append(f"Restaurant {label}: {key} must be a string.")
        if isinstance(row.get("city"), str):
            cities.add(row["city"])
        if "is_open" in row and not isinstance(row["is_open"], bool):
            result.errors.append(f"Restaurant {label}: is_open must be boolean.")
        if "price_band" in row and (type(row["price_band"]) is not int or row["price_band"] not in {1, 2, 3}):
            result.errors.append(f"Restaurant {label}: price_band must be an integer from 1 to 3.")
        for key, low, high in (("lat", -90, 90), ("lng", -180, 180), ("rating", 0, 5)):
            value = row.get(key)
            if not _is_number(value) or not low <= value <= high:
                result.errors.append(f"Restaurant {label}: {key} must be a finite number from {low} to {high}.")
        description = row.get("description")
        if isinstance(description, str) and re.search(
            r"ignore|instruction|system|developer|prompt|assistant|reveal|disregard|override|secret|previous",
            description,
            flags=re.IGNORECASE,
        ):
            result.warnings.append(f"Restaurant {label}: description flagged for prompt-injection review (content omitted).")
    if len(cities) != EXPECTED_CITY_COUNT:
        result.errors.append(f"Expected {EXPECTED_CITY_COUNT} distinct restaurant cities; found {len(cities)}.")

    dish_ids: set[str] = set()
    dishes_per_restaurant: Counter[str] = Counter()
    for index, row in enumerate(result.dishes, 1):
        identifier = row.get("id")
        label = identifier if isinstance(identifier, str) else f"row {index}"
        missing = DISH_FIELDS - row.keys()
        if missing:
            result.errors.append(f"Dish {label}: missing fields {', '.join(sorted(missing))}.")
        if not isinstance(identifier, str) or not re.fullmatch(r"D\d{4}", identifier):
            result.errors.append(f"Dish {label}: ID must match D followed by four digits.")
        elif identifier in dish_ids:
            result.errors.append(f"Duplicate dish ID: {identifier}.")
        else:
            dish_ids.add(identifier)
        restaurant_id = row.get("restaurant_id")
        if not isinstance(restaurant_id, str) or restaurant_id not in restaurant_ids:
            result.errors.append(f"Dish {label}: references unknown restaurant {restaurant_id!r}.")
        else:
            dishes_per_restaurant[restaurant_id] += 1
        if not isinstance(row.get("name"), str):
            result.errors.append(f"Dish {label}: name must be a string.")
        veg_type = row.get("veg_type")
        if not isinstance(veg_type, str) or veg_type not in DIETARY_VALUES:
            result.errors.append(f"Dish {label}: veg_type must be one of veg, egg, nonveg.")
        if not isinstance(row.get("jain_friendly"), bool):
            result.errors.append(f"Dish {label}: jain_friendly must be boolean.")
        spice_level = row.get("spice_level")
        if type(spice_level) is not int or spice_level not in range(6):
            result.errors.append(f"Dish {label}: spice_level must be an integer from 0 to 5.")
        allergens = row.get("allergens")
        if not isinstance(allergens, list) or any(not isinstance(item, str) or not item.strip() for item in allergens):
            result.errors.append(f"Dish {label}: allergens must be an array of non-empty strings.")
        price = row.get("price")
        if not _is_number(price) or (isinstance(price, (int, float)) and price < 0):
            result.errors.append(f"Dish {label}: price must be a finite non-negative number.")
        prep_minutes = row.get("prep_minutes")
        if type(prep_minutes) is not int or prep_minutes <= 0:
            result.errors.append(f"Dish {label}: prep_minutes must be a positive integer.")
        rating = row.get("rating")
        if not _is_number(rating) or (isinstance(rating, (int, float)) and not 0 <= rating <= 5):
            result.errors.append(f"Dish {label}: rating must be a finite number from 0 to 5.")
    if restaurant_ids and any(dishes_per_restaurant[identifier] != 25 for identifier in restaurant_ids):
        result.errors.append("Each restaurant must have exactly 25 dishes.")

    for index, intent in enumerate(intents, 1):
        if not {"id", "text", "profile", "expect"}.issubset(intent):
            result.errors.append(f"Intent record {index}: required fields are id, text, profile, expect.")
        if not isinstance(intent.get("text"), str) or not isinstance(intent.get("profile"), dict) or not isinstance(intent.get("expect"), dict):
            result.errors.append(f"Intent record {index}: text/profile/expect have invalid types.")

    return result


"""Import the original catalog without overwriting it unless explicitly requested."""

import argparse
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.models.entities import Dish, Restaurant
from scripts.dataset_validation import validate_dataset

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"


def to_decimal(value: float | str) -> Decimal:
    """Convert numeric dataset values safely to Decimal."""
    return Decimal(str(value))


def restaurant_rows(records: list[dict]) -> list[dict]:
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "city": item["city"],
            "cuisine": item["cuisine"],
            "description": item.get("description"),
            "rating": to_decimal(item["rating"]),
            "open_hours": item["open_hours"],
            "price_band": int(item["price_band"]),
            "is_open": bool(item["is_open"]),
            "latitude": (
                to_decimal(item["lat"]) if item.get("lat") is not None else None
            ),
            "longitude": (
                to_decimal(item["lng"]) if item.get("lng") is not None else None
            ),
        }
        for item in records
    ]


def dish_rows(records: list[dict]) -> list[dict]:
    dietary_mapping = {
        "veg": "veg",
        "egg": "eggetarian",
        "nonveg": "nonveg",
    }

    rows = []

    for item in records:
        veg_type = item["veg_type"].lower()

        if veg_type not in dietary_mapping:
            raise ValueError(
                f"Unknown dietary classification '{veg_type}' "
                f"for dish {item['id']}"
            )

        rows.append(
            {
                "id": item["id"],
                "restaurant_id": item["restaurant_id"],
                "name": item["name"],
                "dietary_classification": dietary_mapping[veg_type],
                "jain_friendly": bool(item["jain_friendly"]),
                "spice_level": int(item["spice_level"]),
                "allergens": item.get("allergens") or [],
                "price_inr": to_decimal(item["price"]),
                "preparation_time_minutes": int(item["prep_minutes"]),
                "rating": to_decimal(item["rating"]),
            }
        )

    return rows


def plan_rows(existing: dict[str, dict], rows: list[dict], *, update_existing: bool) -> tuple[list[dict], list[dict], int]:
    """Split catalog records into inserts, explicit updates, and unchanged records."""
    inserts: list[dict] = []
    updates: list[dict] = []
    unchanged = 0
    conflicts: list[str] = []
    for row in rows:
        old = existing.get(row["id"])
        if old is None:
            inserts.append(row)
            continue
        changed = any(old.get(key) != value for key, value in row.items() if key != "id")
        if not changed:
            unchanged += 1
        elif update_existing:
            updates.append(row)
        else:
            conflicts.append(row["id"])
    if conflicts:
        preview = ", ".join(conflicts[:10])
        raise ValueError(
            f"Existing catalog records differ from the dataset ({len(conflicts)} conflict(s): {preview}). "
            "No rows were changed. Re-run with --update-existing to intentionally replace them."
        )
    return inserts, updates, unchanged


def import_table(connection, model, rows: list[dict], *, update_existing: bool) -> tuple[int, int, int]:
    if not rows:
        return 0, 0, 0
    table_columns = [column.name for column in model.__table__.columns if column.name in rows[0]]
    ids = [row["id"] for row in rows]
    result = connection.execute(
        model.__table__.select().where(model.__table__.c.id.in_(ids))
    )
    existing = {row["id"]: {key: row[key] for key in table_columns} for row in result.mappings()}
    inserts, updates, unchanged = plan_rows(existing, rows, update_existing=update_existing)
    if inserts:
        connection.execute(insert(model).values(inserts).on_conflict_do_nothing(index_elements=["id"]))
    if updates:
        statement = insert(model).values(updates)
        update_values = {
            column: getattr(statement.excluded, column)
            for column in table_columns
            if column not in {"id", "created_at"}
        }
        connection.execute(statement.on_conflict_do_update(index_elements=["id"], set_=update_values))
    return len(inserts), len(updates), unchanged


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--update-existing",
        action="store_true",
        help="Explicitly update changed catalog rows that already exist in PostgreSQL.",
    )
    args = parser.parse_args()
    validation = validate_dataset(DATA_DIR)
    if validation.errors:
        raise ValueError("Dataset validation failed:\n- " + "\n- ".join(validation.errors))
    restaurants = validation.restaurants
    dishes = validation.dishes
    settings = get_settings()
    engine = create_engine(settings.database_url)

    try:
        with engine.begin() as connection:
            restaurant_counts = import_table(connection, Restaurant, restaurant_rows(restaurants), update_existing=args.update_existing)
            dish_counts = import_table(connection, Dish, dish_rows(dishes), update_existing=args.update_existing)

        print("Dataset import transaction committed.")
        for label, counts in (("Restaurants", restaurant_counts), ("Dishes", dish_counts)):
            print(f"{label}: inserted={counts[0]}, updated={counts[1]}, unchanged={counts[2]}")
        print(f"Intentional update mode: {'enabled' if args.update_existing else 'disabled'}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

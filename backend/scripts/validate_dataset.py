"""Validate the original contest dataset without printing description contents."""

from pathlib import Path

from scripts.dataset_validation import validate_dataset


def main() -> int:
    data_dir = Path(__file__).resolve().parents[2] / "data"
    result = validate_dataset(data_dir)
    print(f"Dataset directory: {data_dir}")
    print(f"Restaurants: {len(result.restaurants)}")
    print(f"Dishes: {len(result.dishes)}")
    if result.errors:
        print(f"Validation failed with {len(result.errors)} error(s):")
        for error in result.errors:
            print(f"- {error}")
        return 1
    print("Validation passed: JSON/CSV consistency, counts, IDs, references, and catalog constraints are valid.")
    if result.warnings:
        print(f"Warnings: {len(result.warnings)} description(s) flagged; contents are not displayed.")
        for warning in result.warnings:
            print(f"- {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

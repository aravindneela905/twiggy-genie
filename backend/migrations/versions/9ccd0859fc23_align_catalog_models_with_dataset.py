"""Align catalog schema with the dataset without duplicating existing columns.

Revision ID: 9ccd0859fc23
Revises: 0001_foundation
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9ccd0859fc23"
down_revision: str | None = "0001_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _columns(table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}


def _add_if_missing(table_name: str, column: sa.Column, *, fill_default: str | None = None) -> None:
    if column.name in _columns(table_name):
        return
    if fill_default is not None:
        column.server_default = sa.text(fill_default)
    op.add_column(table_name, column)
    if fill_default is not None:
        op.alter_column(table_name, column.name, server_default=None)


def _check_if_missing(table_name: str, name: str, condition: str) -> None:
    checks = {item["name"] for item in sa.inspect(op.get_bind()).get_check_constraints(table_name)}
    if name not in checks:
        op.create_check_constraint(name, table_name, condition)


def upgrade() -> None:
    # The foundation migration creates current ORM metadata on a fresh database.
    # Existing databases may have either the earlier base schema or the current
    # catalog columns, so this revision adds only columns that are absent.
    _add_if_missing("dishes", sa.Column("rating", sa.Numeric(2, 1), nullable=False), fill_default="0")

    spice_type = next(
        column["type"] for column in sa.inspect(op.get_bind()).get_columns("dishes")
        if column["name"] == "spice_level"
    )
    if not isinstance(spice_type, sa.Integer):
        op.alter_column(
            "dishes", "spice_level", existing_type=spice_type,
            type_=sa.Integer(), existing_nullable=False,
            postgresql_using="spice_level::integer",
        )

    _add_if_missing("restaurants", sa.Column("cuisine", sa.String(120), nullable=False), fill_default="'Unknown'")
    _add_if_missing("restaurants", sa.Column("rating", sa.Numeric(2, 1), nullable=False), fill_default="0")
    _add_if_missing("restaurants", sa.Column("open_hours", sa.String(30), nullable=False), fill_default="'Unknown'")
    _add_if_missing("restaurants", sa.Column("price_band", sa.Integer(), nullable=False), fill_default="1")

    _check_if_missing("restaurants", "ck_restaurant_rating_range", "rating >= 0 AND rating <= 5")
    _check_if_missing("restaurants", "ck_restaurant_price_band_range", "price_band BETWEEN 1 AND 3")
    _check_if_missing("dishes", "ck_dish_rating_range", "rating >= 0 AND rating <= 5")
    _check_if_missing("dishes", "ck_dish_spice_level_range", "spice_level BETWEEN 0 AND 5")


def downgrade() -> None:
    # Reversing this compatibility migration could discard catalog information.
    # Keep rollback explicit and non-destructive; forward fixes should use a new revision.
    raise NotImplementedError("This compatibility migration is intentionally non-reversible to protect catalog data.")

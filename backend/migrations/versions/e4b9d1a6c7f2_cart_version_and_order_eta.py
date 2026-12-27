"""Add cart versioning and persisted delivery estimate.

Revision ID: e4b9d1a6c7f2
Revises: 9ccd0859fc23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e4b9d1a6c7f2"
down_revision: str | None = "9ccd0859fc23"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _column_names(table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}


def _ensure_check(table_name: str, name: str, condition: str) -> None:
    existing = {item["name"] for item in sa.inspect(op.get_bind()).get_check_constraints(table_name)}
    if name not in existing:
        op.create_check_constraint(name, table_name, condition)


def upgrade() -> None:
    if "version" not in _column_names("carts"):
        op.add_column("carts", sa.Column("version", sa.Integer(), server_default=sa.text("0"), nullable=False))
    if "estimated_delivery_minutes" not in _column_names("orders"):
        op.add_column("orders", sa.Column("estimated_delivery_minutes", sa.Integer(), nullable=True))
    _ensure_check("carts", "ck_cart_version_nonnegative", "version >= 0")
    _ensure_check(
        "orders",
        "ck_order_eta_positive",
        "estimated_delivery_minutes IS NULL OR estimated_delivery_minutes > 0",
    )


def downgrade() -> None:
    raise NotImplementedError("Downgrade is disabled to avoid discarding cart versions or delivery estimates.")

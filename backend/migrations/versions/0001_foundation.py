"""Initial foundation schema.

Revision ID: 0001_foundation
Revises:
"""
from alembic import op

from app.models import Base

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # This first revision is generated from the reviewed ORM metadata. Keep model
    # metadata changes in later revisions; do not edit this revision after release.
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())

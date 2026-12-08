"""Replace confidence_score with legibility on extracted_fields

Revision ID: 002_replace_confidence_with_legibility
Revises: 001_initial_schema
Create Date: 2026-12-08 16:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "002_replace_confidence_with_legibility"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "extracted_fields",
        sa.Column("legibility", sa.String(length=20), nullable=False, server_default="clear"),
    )
    op.drop_column("extracted_fields", "confidence_score")


def downgrade() -> None:
    op.add_column(
        "extracted_fields",
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0.0"),
    )
    op.drop_column("extracted_fields", "legibility")

"""Add indexes on foreign keys and dossiers.student_id

Revision ID: 003_add_fk_indexes
Revises: 002_legibility_column
Create Date: 2026-12-17 19:20:00.000000

"""
from typing import Sequence, Union
from alembic import op

revision: str = "003_add_fk_indexes"
down_revision: Union[str, None] = "002_legibility_column"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_dossiers_student_id", "dossiers", ["student_id"])
    op.create_index("ix_source_documents_dossier_id", "source_documents", ["dossier_id"])
    op.create_index(
        "ix_dossier_status_transitions_dossier_id",
        "dossier_status_transitions",
        ["dossier_id"],
    )
    op.create_index("ix_extracted_fields_dossier_id", "extracted_fields", ["dossier_id"])
    op.create_index("ix_crm_sync_records_dossier_id", "crm_sync_records", ["dossier_id"])
    op.create_index("ix_review_audit_events_dossier_id", "review_audit_events", ["dossier_id"])


def downgrade() -> None:
    op.drop_index("ix_review_audit_events_dossier_id", table_name="review_audit_events")
    op.drop_index("ix_crm_sync_records_dossier_id", table_name="crm_sync_records")
    op.drop_index("ix_extracted_fields_dossier_id", table_name="extracted_fields")
    op.drop_index(
        "ix_dossier_status_transitions_dossier_id",
        table_name="dossier_status_transitions",
    )
    op.drop_index("ix_source_documents_dossier_id", table_name="source_documents")
    op.drop_index("ix_dossiers_student_id", table_name="dossiers")

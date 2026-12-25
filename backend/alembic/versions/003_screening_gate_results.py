"""Persist the pretrained four-class screening decision per uploaded image.

Revision ID: 003_screening_gate_results
Revises: 002_chat_attach_report_share
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "003_screening_gate_results"
down_revision: Union[str, None] = "002_chat_attach_report_share"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("screening_images", sa.Column("screening_decision", sa.String(length=20), nullable=True))
    op.add_column("screening_images", sa.Column("screening_confidence", sa.Numeric(precision=5, scale=4), nullable=True))
    op.add_column("screening_images", sa.Column("screening_probabilities", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.create_check_constraint(
        "chk_screening_images_decision",
        "screening_images",
        "screening_decision IN ('healthy', 'unhealthy', 'uncertain')",
    )
    op.create_check_constraint(
        "chk_screening_images_confidence",
        "screening_images",
        "screening_confidence >= 0.0 AND screening_confidence <= 1.0",
    )


def downgrade() -> None:
    op.drop_constraint("chk_screening_images_confidence", "screening_images", type_="check")
    op.drop_constraint("chk_screening_images_decision", "screening_images", type_="check")
    op.drop_column("screening_images", "screening_probabilities")
    op.drop_column("screening_images", "screening_confidence")
    op.drop_column("screening_images", "screening_decision")

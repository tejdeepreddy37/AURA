"""add_phase2_version_lineage_columns

Revision ID: 857f6f905c03
Revises: 3eda0d902023
Create Date: 2026-09-18 07:44:50.452449

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = '857f6f905c03'
down_revision: Union[str, None] = '3eda0d902023'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column('dataset_versions', sa.Column('parent_version_id', sa.String(length=36), nullable=True))
    op.add_column('dataset_versions', sa.Column('derivation_type', sa.String(length=50), server_default='RAW', nullable=False))
    op.add_column('dataset_versions', sa.Column('lineage_metadata_json', sa.JSON(), server_default='{}', nullable=False))
    op.create_index(op.f('ix_dataset_versions_parent_version_id'), 'dataset_versions', ['parent_version_id'], unique=False)

def downgrade() -> None:
    op.drop_index(op.f('ix_dataset_versions_parent_version_id'), table_name='dataset_versions')
    op.drop_column('dataset_versions', 'lineage_metadata_json')
    op.drop_column('dataset_versions', 'derivation_type')
    op.drop_column('dataset_versions', 'parent_version_id')

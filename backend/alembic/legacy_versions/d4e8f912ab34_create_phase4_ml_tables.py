"""create_phase4_ml_tables

Revision ID: d4e8f912ab34
Revises: 857f6f905c03
Create Date: 2026-09-18 08:35:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'd4e8f912ab34'
down_revision: Union[str, None] = '857f6f905c03'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. Create experiments table
    op.create_table(
        'experiments',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('session_id', sa.String(length=36), sa.ForeignKey('sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_version_id', sa.String(length=36), sa.ForeignKey('dataset_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('target_column', sa.String(length=100), nullable=False),
        sa.Column('task_type', sa.String(length=50), nullable=False),
        sa.Column('model_algorithm', sa.String(length=100), nullable=False),
        sa.Column('feature_schema_json', sa.JSON(), nullable=False),
        sa.Column('excluded_features_json', sa.JSON(), nullable=False),
        sa.Column('split_config_json', sa.JSON(), nullable=False),
        sa.Column('cv_config_json', sa.JSON(), nullable=False),
        sa.Column('hyperparameters_json', sa.JSON(), nullable=False),
        sa.Column('metrics_json', sa.JSON(), nullable=False),
        sa.Column('training_time_ms', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('artifact_path', sa.String(length=512), nullable=True),
        sa.Column('artifact_hash_sha256', sa.String(length=64), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='COMPLETED'),
        sa.Column('error_message', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_experiments_session_id'), 'experiments', ['session_id'], unique=False)
    op.create_index(op.f('ix_experiments_dataset_id'), 'experiments', ['dataset_id'], unique=False)
    op.create_index(op.f('ix_experiments_dataset_version_id'), 'experiments', ['dataset_version_id'], unique=False)

    # 2. Create registered_models table
    op.create_table(
        'registered_models',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('session_id', sa.String(length=36), sa.ForeignKey('sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_version_id', sa.String(length=36), sa.ForeignKey('dataset_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('experiment_id', sa.String(length=36), sa.ForeignKey('experiments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('model_algorithm', sa.String(length=100), nullable=False),
        sa.Column('task_type', sa.String(length=50), nullable=False),
        sa.Column('target_column', sa.String(length=100), nullable=False),
        sa.Column('feature_schema_json', sa.JSON(), nullable=False),
        sa.Column('metrics_summary_json', sa.JSON(), nullable=False),
        sa.Column('artifact_path', sa.String(length=512), nullable=False),
        sa.Column('artifact_hash_sha256', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='TRAINED'),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_registered_models_session_id'), 'registered_models', ['session_id'], unique=False)
    op.create_index(op.f('ix_registered_models_dataset_id'), 'registered_models', ['dataset_id'], unique=False)
    op.create_index(op.f('ix_registered_models_dataset_version_id'), 'registered_models', ['dataset_version_id'], unique=False)
    op.create_index(op.f('ix_registered_models_experiment_id'), 'registered_models', ['experiment_id'], unique=False)

def downgrade() -> None:
    op.drop_table('registered_models')
    op.drop_table('experiments')

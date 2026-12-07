"""create_phase7_decision_tables

Revision ID: e7f1a23b4567
Revises: d4e8f912ab34
Create Date: 2026-09-18 12:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'e7f1a23b4567'
down_revision: Union[str, None] = 'd4e8f912ab34'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. decisions table
    op.create_table(
        'decisions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('session_id', sa.String(length=36), sa.ForeignKey('sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_version_id', sa.String(length=36), sa.ForeignKey('dataset_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('decision_question', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='DRAFT'),
        sa.Column('selected_option_id', sa.String(length=36), nullable=True),
        sa.Column('human_decision_notes', sa.Text(), nullable=True),
        sa.Column('decided_at', sa.DateTime(), nullable=True),
        sa.Column('decided_by', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_decisions_session_id'), 'decisions', ['session_id'], unique=False)
    op.create_index(op.f('ix_decisions_dataset_id'), 'decisions', ['dataset_id'], unique=False)
    op.create_index(op.f('ix_decisions_dataset_version_id'), 'decisions', ['dataset_version_id'], unique=False)

    # 2. decision_criteria table
    op.create_table(
        'decision_criteria',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('decision_id', sa.String(length=36), sa.ForeignKey('decisions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('criterion_type', sa.String(length=32), nullable=False),
        sa.Column('source_column', sa.String(length=100), nullable=True),
        sa.Column('direction', sa.String(length=16), nullable=False),
        sa.Column('unit', sa.String(length=32), nullable=True),
        sa.Column('target_value', sa.Float(), nullable=True),
        sa.Column('min_threshold', sa.Float(), nullable=True),
        sa.Column('max_threshold', sa.Float(), nullable=True),
        sa.Column('weight', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_decision_criteria_decision_id'), 'decision_criteria', ['decision_id'], unique=False)

    # 3. decision_options table
    op.create_table(
        'decision_options',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('decision_id', sa.String(length=36), sa.ForeignKey('decisions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('option_type', sa.String(length=32), nullable=False, server_default='HISTORICAL_SEGMENT'),
        sa.Column('is_baseline', sa.Boolean(), nullable=False, server_default=sa.text('0')),
        sa.Column('filter_config', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_decision_options_decision_id'), 'decision_options', ['decision_id'], unique=False)

    # 4. decision_option_metrics table
    op.create_table(
        'decision_option_metrics',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('option_id', sa.String(length=36), sa.ForeignKey('decision_options.id', ondelete='CASCADE'), nullable=False),
        sa.Column('criterion_id', sa.String(length=36), sa.ForeignKey('decision_criteria.id', ondelete='CASCADE'), nullable=False),
        sa.Column('computed_value', sa.Float(), nullable=True),
        sa.Column('display_value', sa.String(length=100), nullable=True),
        sa.Column('evidence_id', sa.String(length=36), sa.ForeignKey('evidence_objects.id', ondelete='SET NULL'), nullable=True),
        sa.Column('evidence_class', sa.String(length=32), nullable=False, server_default='DIRECT_COMPUTATION'),
        sa.Column('uncertainty_lower', sa.Float(), nullable=True),
        sa.Column('uncertainty_upper', sa.Float(), nullable=True),
        sa.Column('sample_size_n', sa.Integer(), nullable=True),
        sa.Column('computation_hash', sa.String(length=64), nullable=False),
        sa.Column('computed_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_decision_option_metrics_option_id'), 'decision_option_metrics', ['option_id'], unique=False)
    op.create_index(op.f('ix_decision_option_metrics_criterion_id'), 'decision_option_metrics', ['criterion_id'], unique=False)

    # 5. decision_scenarios table
    op.create_table(
        'decision_scenarios',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('decision_id', sa.String(length=36), sa.ForeignKey('decisions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('option_id', sa.String(length=36), sa.ForeignKey('decision_options.id', ondelete='SET NULL'), nullable=True),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('scenario_type', sa.String(length=32), nullable=False, server_default='MODEL_SENSITIVITY'),
        sa.Column('model_id', sa.String(length=36), sa.ForeignKey('registered_models.id', ondelete='SET NULL'), nullable=True),
        sa.Column('perturbation_spec', sa.JSON(), nullable=False),
        sa.Column('simulated_metrics', sa.JSON(), nullable=False),
        sa.Column('evidence_ids', sa.JSON(), nullable=False),
        sa.Column('computation_hash', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_decision_scenarios_decision_id'), 'decision_scenarios', ['decision_id'], unique=False)
    op.create_index(op.f('ix_decision_scenarios_option_id'), 'decision_scenarios', ['option_id'], unique=False)

    # 6. decision_assumptions table
    op.create_table(
        'decision_assumptions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('decision_id', sa.String(length=36), sa.ForeignKey('decisions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('statement', sa.Text(), nullable=False),
        sa.Column('category', sa.String(length=32), nullable=False, server_default='OPERATIONAL'),
        sa.Column('confidence_status', sa.String(length=32), nullable=False, server_default='USER_ASSERTED'),
        sa.Column('sensitivity_status', sa.String(length=32), nullable=False, server_default='UNTESTED'),
        sa.Column('impact_description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_decision_assumptions_decision_id'), 'decision_assumptions', ['decision_id'], unique=False)

    # 7. decision_audit_events table
    op.create_table(
        'decision_audit_events',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('decision_id', sa.String(length=36), sa.ForeignKey('decisions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('event_type', sa.String(length=32), nullable=False),
        sa.Column('actor', sa.String(length=100), nullable=False, server_default='user'),
        sa.Column('previous_state', sa.JSON(), nullable=True),
        sa.Column('new_state', sa.JSON(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('timestamp', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_decision_audit_events_decision_id'), 'decision_audit_events', ['decision_id'], unique=False)

def downgrade() -> None:
    op.drop_table('decision_audit_events')
    op.drop_table('decision_assumptions')
    op.drop_table('decision_scenarios')
    op.drop_table('decision_option_metrics')
    op.drop_table('decision_options')
    op.drop_table('decision_criteria')
    op.drop_table('decisions')

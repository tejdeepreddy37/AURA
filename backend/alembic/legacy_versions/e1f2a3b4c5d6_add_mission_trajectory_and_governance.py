"""add mission trajectory and governance

Revision ID: e1f2a3b4c5d6
Revises: d2e3f4a5b6c7
Create Date: 2026-09-25 21:45:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'e1f2a3b4c5d6'
down_revision = 'd2e3f4a5b6c7'
branch_labels = None
depends_on = None

def upgrade() -> None:
    # 1. Add execution_context_json to missions
    with op.batch_alter_table('missions') as batch_op:
        batch_op.add_column(sa.Column('execution_context_json', sa.JSON(), nullable=True, server_default='{}'))

    # 2. Add versioning and health columns to sandbox_states
    with op.batch_alter_table('sandbox_states') as batch_op:
        batch_op.add_column(sa.Column('system_health', sa.String(length=50), nullable=True, server_default='FAULT_INJECTED'))
        batch_op.add_column(sa.Column('state_version', sa.Integer(), nullable=True, server_default='1'))
        batch_op.add_column(sa.Column('state_hash_sha256', sa.String(length=64), nullable=True, server_default=''))
        batch_op.add_column(sa.Column('active_fault_id', sa.String(length=100), nullable=True))

    # 3. Create mission_trajectory_events table
    op.create_table(
        'mission_trajectory_events',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('step_number', sa.Integer(), nullable=False, index=True),
        sa.Column('event_type', sa.String(length=50), nullable=False, index=True),
        sa.Column('acting_agent', sa.String(length=50), nullable=False),
        sa.Column('target_agent', sa.String(length=50), nullable=True),
        sa.Column('action_type', sa.String(length=100), nullable=True),
        sa.Column('tool_name', sa.String(length=100), nullable=True),
        sa.Column('rationale', sa.Text(), nullable=False, server_default=''),
        sa.Column('deliberation_context_json', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('parameters_json', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('evidence_ids_produced', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('hypothesis_deltas_json', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('sandbox_before_hash', sa.String(length=64), nullable=True),
        sa.Column('sandbox_after_hash', sa.String(length=64), nullable=True),
        sa.Column('sandbox_metrics_delta_json', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('governance_tier', sa.String(length=50), nullable=True),
        sa.Column('governance_approved', sa.Boolean(), nullable=True),
        sa.Column('verification_status', sa.String(length=50), nullable=True),
        sa.Column('replan_trigger', sa.String(length=100), nullable=True),
        sa.Column('event_hash', sa.String(length=64), nullable=False, server_default=''),
        sa.Column('previous_event_hash', sa.String(length=64), nullable=False, server_default=''),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now())
    )

    # 4. Create governance_decision_records table
    op.create_table(
        'governance_decision_records',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('intervention_id', sa.String(length=36), sa.ForeignKey('interventions.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('action_type', sa.String(length=100), nullable=False),
        sa.Column('governance_tier', sa.String(length=50), nullable=False),
        sa.Column('risk_level', sa.String(length=20), nullable=False),
        sa.Column('reversibility', sa.Boolean(), nullable=False),
        sa.Column('authorized', sa.Boolean(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('required_role', sa.String(length=50), nullable=True),
        sa.Column('approver_user_id', sa.String(length=36), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now())
    )

def downgrade() -> None:
    op.drop_table('governance_decision_records')
    op.drop_table('mission_trajectory_events')
    with op.batch_alter_table('sandbox_states') as batch_op:
        batch_op.drop_column('active_fault_id')
        batch_op.drop_column('state_hash_sha256')
        batch_op.drop_column('state_version')
        batch_op.drop_column('system_health')
    with op.batch_alter_table('missions') as batch_op:
        batch_op.drop_column('execution_context_json')

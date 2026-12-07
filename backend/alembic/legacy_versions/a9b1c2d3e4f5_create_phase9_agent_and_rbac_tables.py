"""create phase 9 agent and rbac tables

Revision ID: a9b1c2d3e4f5
Revises: f8a1b2c3d4e5
Create Date: 2026-09-19 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import sqlite

# revision identifiers, used by Alembic.
revision = 'a9b1c2d3e4f5'
down_revision = 'f8a1b2c3d4e5'
branch_labels = None
depends_on = None

def upgrade() -> None:
    # 1. users table
    op.create_table(
        'users',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    # 2. roles table
    op.create_table(
        'roles',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('name', sa.String(length=50), nullable=False),
        sa.Column('description', sa.String(length=512), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_roles_name', 'roles', ['name'], unique=True)

    # 3. permissions table
    op.create_table(
        'permissions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('code', sa.String(length=100), nullable=False),
        sa.Column('module', sa.String(length=50), nullable=False),
        sa.Column('description', sa.String(length=512), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_permissions_code', 'permissions', ['code'], unique=True)
    op.create_index('ix_permissions_module', 'permissions', ['module'])

    # 4. role_permissions table
    op.create_table(
        'role_permissions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('role_id', sa.String(length=36), sa.ForeignKey('roles.id', ondelete='CASCADE'), nullable=False),
        sa.Column('permission_id', sa.String(length=36), sa.ForeignKey('permissions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_role_permissions_role_id', 'role_permissions', ['role_id'])
    op.create_index('ix_role_permissions_permission_id', 'role_permissions', ['permission_id'])

    # 5. user_roles table
    op.create_table(
        'user_roles',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role_id', sa.String(length=36), sa.ForeignKey('roles.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_user_roles_user_id', 'user_roles', ['user_id'])
    op.create_index('ix_user_roles_role_id', 'user_roles', ['role_id'])

    # 6. resource_permissions table
    op.create_table(
        'resource_permissions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('resource_type', sa.String(length=50), nullable=False),
        sa.Column('resource_id', sa.String(length=36), nullable=False),
        sa.Column('access_level', sa.String(length=20), nullable=False),
        sa.Column('granted_by', sa.String(length=36), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_resource_permissions_user_id', 'resource_permissions', ['user_id'])
    op.create_index('ix_resource_permissions_resource_type', 'resource_permissions', ['resource_type'])
    op.create_index('ix_resource_permissions_resource_id', 'resource_permissions', ['resource_id'])

    # 7. agent_executions table
    op.create_table(
        'agent_executions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('session_id', sa.String(length=36), sa.ForeignKey('sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), nullable=False),
        sa.Column('dataset_version_id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('intent', sa.String(length=100), nullable=False),
        sa.Column('goal_description', sa.Text(), nullable=False),
        sa.Column('overall_status', sa.String(length=20), nullable=False),
        sa.Column('plan_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True)
    )
    op.create_index('ix_agent_executions_session_id', 'agent_executions', ['session_id'])
    op.create_index('ix_agent_executions_dataset_id', 'agent_executions', ['dataset_id'])
    op.create_index('ix_agent_executions_dataset_version_id', 'agent_executions', ['dataset_version_id'])
    op.create_index('ix_agent_executions_user_id', 'agent_executions', ['user_id'])
    op.create_index('ix_agent_executions_overall_status', 'agent_executions', ['overall_status'])

    # 8. agent_runs table
    op.create_table(
        'agent_runs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('execution_id', sa.String(length=36), sa.ForeignKey('agent_executions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('step_id', sa.String(length=50), nullable=False),
        sa.Column('agent_type', sa.String(length=50), nullable=False),
        sa.Column('tool_name', sa.String(length=100), nullable=False),
        sa.Column('rationale', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('parameters_json', sa.JSON(), nullable=False),
        sa.Column('produced_evidence_ids_json', sa.JSON(), nullable=False),
        sa.Column('produced_evidence_hashes_json', sa.JSON(), nullable=False),
        sa.Column('output_summary_json', sa.JSON(), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('limitations_json', sa.JSON(), nullable=False),
        sa.Column('duration_ms', sa.Float(), nullable=True),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True)
    )
    op.create_index('ix_agent_runs_execution_id', 'agent_runs', ['execution_id'])
    op.create_index('ix_agent_runs_step_id', 'agent_runs', ['step_id'])
    op.create_index('ix_agent_runs_agent_type', 'agent_runs', ['agent_type'])
    op.create_index('ix_agent_runs_status', 'agent_runs', ['status'])

    # 9. audit_events table
    op.create_table(
        'audit_events',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('event_type', sa.String(length=100), nullable=False),
        sa.Column('user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('session_id', sa.String(length=36), sa.ForeignKey('sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), nullable=True),
        sa.Column('dataset_version_id', sa.String(length=36), nullable=True),
        sa.Column('resource_type', sa.String(length=50), nullable=True),
        sa.Column('resource_id', sa.String(length=36), nullable=True),
        sa.Column('execution_id', sa.String(length=36), nullable=True),
        sa.Column('agent_type', sa.String(length=50), nullable=True),
        sa.Column('action_status', sa.String(length=20), nullable=False),
        sa.Column('details_json', sa.JSON(), nullable=False),
        sa.Column('ip_address', sa.String(length=45), nullable=True),
        sa.Column('user_agent', sa.String(length=255), nullable=True),
        sa.Column('timestamp', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_audit_events_event_type', 'audit_events', ['event_type'])
    op.create_index('ix_audit_events_user_id', 'audit_events', ['user_id'])
    op.create_index('ix_audit_events_session_id', 'audit_events', ['session_id'])
    op.create_index('ix_audit_events_dataset_id', 'audit_events', ['dataset_id'])
    op.create_index('ix_audit_events_dataset_version_id', 'audit_events', ['dataset_version_id'])
    op.create_index('ix_audit_events_execution_id', 'audit_events', ['execution_id'])
    op.create_index('ix_audit_events_timestamp', 'audit_events', ['timestamp'])

    # 10. add user_id column to sessions
    op.add_column('sessions', sa.Column('user_id', sa.String(length=36), nullable=True))
    op.create_index('ix_sessions_user_id', 'sessions', ['user_id'])

def downgrade() -> None:
    op.drop_index('ix_sessions_user_id', table_name='sessions')
    op.drop_column('sessions', 'user_id')
    op.drop_table('audit_events')
    op.drop_table('agent_runs')
    op.drop_table('agent_executions')
    op.drop_table('resource_permissions')
    op.drop_table('user_roles')
    op.drop_table('role_permissions')
    op.drop_table('permissions')
    op.drop_table('roles')
    op.drop_table('users')

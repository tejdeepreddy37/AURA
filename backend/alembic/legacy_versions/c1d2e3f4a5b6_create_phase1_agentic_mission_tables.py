"""create phase1 agentic mission tables

Revision ID: c1d2e3f4a5b6
Revises: b1c2d3e4f5a6
Create Date: 2026-09-25 20:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'c1d2e3f4a5b6'
down_revision = 'b1c2d3e4f5a6'
branch_labels = None
depends_on = None

def upgrade() -> None:
    # 1. missions table
    op.create_table(
        'missions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('session_id', sa.String(length=36), sa.ForeignKey('sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), nullable=False),
        sa.Column('dataset_version_id', sa.String(length=36), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False, server_default='Operational Diagnosis & Recovery Mission'),
        sa.Column('operational_state', sa.String(length=50), nullable=False, server_default='DEGRADED'),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='ACTIVE'),
        sa.Column('action_budget', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('actions_used', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('investigation_budget', sa.Integer(), nullable=False, server_default='20'),
        sa.Column('investigations_used', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('resolution_summary', sa.Text(), nullable=True),
        sa.Column('escalation_reason', sa.Text(), nullable=True),
        sa.Column('root_cause_hypothesis_id', sa.String(length=36), nullable=True),
        sa.Column('scenario_id', sa.String(length=50), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('resolved_at', sa.DateTime(), nullable=True)
    )
    op.create_index('ix_missions_session_id', 'missions', ['session_id'])
    op.create_index('ix_missions_dataset_id', 'missions', ['dataset_id'])
    op.create_index('ix_missions_dataset_version_id', 'missions', ['dataset_version_id'])
    op.create_index('ix_missions_status', 'missions', ['status'])
    op.create_index('ix_missions_operational_state', 'missions', ['operational_state'])

    # 2. hypotheses table
    op.create_table(
        'hypotheses',
        sa.Column('id', sa.String(length=50), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='ACTIVE'),
        sa.Column('supporting_evidence', sa.JSON(), nullable=False),
        sa.Column('contradicting_evidence', sa.JSON(), nullable=False),
        sa.Column('tests_attempted', sa.JSON(), nullable=False),
        sa.Column('next_test', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_hypotheses_mission_id', 'hypotheses', ['mission_id'])
    op.create_index('ix_hypotheses_status', 'hypotheses', ['status'])

    # 3. investigation_requests table
    op.create_table(
        'investigation_requests',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('requester_agent', sa.String(length=50), nullable=False),
        sa.Column('target_agent', sa.String(length=50), nullable=False),
        sa.Column('hypothesis_id', sa.String(length=50), nullable=True),
        sa.Column('objective', sa.Text(), nullable=False),
        sa.Column('tool_name', sa.String(length=100), nullable=False),
        sa.Column('parameters_json', sa.JSON(), nullable=False),
        sa.Column('rationale', sa.Text(), nullable=False),
        sa.Column('expected_evidence_type', sa.String(length=100), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='COMPLETED'),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_investigation_requests_mission_id', 'investigation_requests', ['mission_id'])
    op.create_index('ix_investigation_requests_target_agent', 'investigation_requests', ['target_agent'])

    # 4. evidence_reports table
    op.create_table(
        'evidence_reports',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('request_id', sa.String(length=36), sa.ForeignKey('investigation_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('producing_agent', sa.String(length=50), nullable=False),
        sa.Column('tool_name', sa.String(length=100), nullable=False),
        sa.Column('evidence_ids', sa.JSON(), nullable=False),
        sa.Column('summary_json', sa.JSON(), nullable=False),
        sa.Column('findings_text', sa.Text(), nullable=False),
        sa.Column('limitations_json', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='SUCCESS'),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_evidence_reports_mission_id', 'evidence_reports', ['mission_id'])
    op.create_index('ix_evidence_reports_request_id', 'evidence_reports', ['request_id'])

    # 5. interventions table
    op.create_table(
        'interventions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('proposing_agent', sa.String(length=50), nullable=False),
        sa.Column('objective', sa.Text(), nullable=False),
        sa.Column('target', sa.String(length=100), nullable=False),
        sa.Column('action_type', sa.String(length=50), nullable=False),
        sa.Column('parameters_json', sa.JSON(), nullable=False),
        sa.Column('preconditions_json', sa.JSON(), nullable=False),
        sa.Column('expected_effect', sa.Text(), nullable=False),
        sa.Column('information_value', sa.String(length=20), nullable=False, server_default='HIGH'),
        sa.Column('risk', sa.String(length=20), nullable=False, server_default='LOW'),
        sa.Column('cost', sa.String(length=20), nullable=False, server_default='LOW'),
        sa.Column('reversibility', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('authorization_level', sa.String(length=50), nullable=False),
        sa.Column('verification_criteria_json', sa.JSON(), nullable=False),
        sa.Column('execution_status', sa.String(length=50), nullable=False, server_default='PROPOSED'),
        sa.Column('actual_outcome_json', sa.JSON(), nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('executed_at', sa.DateTime(), nullable=True)
    )
    op.create_index('ix_interventions_mission_id', 'interventions', ['mission_id'])
    op.create_index('ix_interventions_execution_status', 'interventions', ['execution_status'])

    # 6. verifications table
    op.create_table(
        'verifications',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('intervention_id', sa.String(length=36), sa.ForeignKey('interventions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('criteria_json', sa.JSON(), nullable=False),
        sa.Column('observed_values_json', sa.JSON(), nullable=False),
        sa.Column('expected_values_json', sa.JSON(), nullable=False),
        sa.Column('result', sa.String(length=50), nullable=False),
        sa.Column('evidence_ids_json', sa.JSON(), nullable=False),
        sa.Column('details', sa.Text(), nullable=True),
        sa.Column('timestamp', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_verifications_mission_id', 'verifications', ['mission_id'])
    op.create_index('ix_verifications_intervention_id', 'verifications', ['intervention_id'])
    op.create_index('ix_verifications_result', 'verifications', ['result'])

    # 7. replan_events table
    op.create_table(
        'replan_events',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('trigger_event', sa.String(length=100), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('failed_hypothesis_id', sa.String(length=50), nullable=True),
        sa.Column('failed_intervention_id', sa.String(length=36), nullable=True),
        sa.Column('recommended_focus', sa.String(length=100), nullable=True),
        sa.Column('timestamp', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_replan_events_mission_id', 'replan_events', ['mission_id'])

    # 8. sandbox_states table
    op.create_table(
        'sandbox_states',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('mission_id', sa.String(length=36), sa.ForeignKey('missions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_version', sa.String(length=50), nullable=False, server_default='v1'),
        sa.Column('transformation_version', sa.String(length=50), nullable=False, server_default='v1'),
        sa.Column('model_version', sa.String(length=50), nullable=False, server_default='v1'),
        sa.Column('decision_rule_version', sa.String(length=50), nullable=False, server_default='v1'),
        sa.Column('observable_metrics', sa.JSON(), nullable=False),
        sa.Column('pipeline_state', sa.JSON(), nullable=False),
        sa.Column('execution_history', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False)
    )
    op.create_index('ix_sandbox_states_mission_id', 'sandbox_states', ['mission_id'], unique=True)

    # 9. scenarios table
    op.create_table(
        'scenarios',
        sa.Column('id', sa.String(length=50), primary_key=True),
        sa.Column('scenario_name', sa.String(length=150), nullable=False),
        sa.Column('initial_state_json', sa.JSON(), nullable=False),
        sa.Column('injected_fault_json', sa.JSON(), nullable=False),
        sa.Column('observable_symptoms', sa.JSON(), nullable=False),
        sa.Column('misleading_evidence', sa.JSON(), nullable=False),
        sa.Column('permitted_interventions', sa.JSON(), nullable=False),
        sa.Column('hidden_ground_truth', sa.JSON(), nullable=False),
        sa.Column('recovery_criteria', sa.JSON(), nullable=False),
        sa.Column('action_budget', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )

def downgrade() -> None:
    op.drop_table('scenarios')
    op.drop_table('sandbox_states')
    op.drop_table('replan_events')
    op.drop_table('verifications')
    op.drop_table('interventions')
    op.drop_table('evidence_reports')
    op.drop_table('investigation_requests')
    op.drop_table('hypotheses')
    op.drop_table('missions')

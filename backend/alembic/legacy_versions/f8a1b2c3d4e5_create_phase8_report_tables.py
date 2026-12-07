"""create_phase8_report_tables

Revision ID: f8a1b2c3d4e5
Revises: e7f1a23b4567
Create Date: 2026-09-18 14:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'f8a1b2c3d4e5'
down_revision: Union[str, None] = 'e7f1a23b4567'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. reports table
    op.create_table(
        'reports',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('session_id', sa.String(length=36), sa.ForeignKey('sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_version_id', sa.String(length=36), sa.ForeignKey('dataset_versions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('decision_id', sa.String(length=36), sa.ForeignKey('decisions.id', ondelete='SET NULL'), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('presentation_mode', sa.String(length=32), nullable=False, server_default='EXECUTIVE'),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='DRAFT'),
        sa.Column('document_content_hash', sa.String(length=64), nullable=True),
        sa.Column('artifact_path', sa.String(length=512), nullable=True),
        sa.Column('artifact_hash_sha256', sa.String(length=64), nullable=True),
        sa.Column('file_size_bytes', sa.Integer(), nullable=True),
        sa.Column('total_pages', sa.Integer(), nullable=True),
        sa.Column('config_json', sa.JSON(), nullable=False),
        sa.Column('summary_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_reports_session_id'), 'reports', ['session_id'], unique=False)
    op.create_index(op.f('ix_reports_dataset_id'), 'reports', ['dataset_id'], unique=False)
    op.create_index(op.f('ix_reports_dataset_version_id'), 'reports', ['dataset_version_id'], unique=False)
    op.create_index(op.f('ix_reports_decision_id'), 'reports', ['decision_id'], unique=False)

    # 2. report_sections table
    op.create_table(
        'report_sections',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('report_id', sa.String(length=36), sa.ForeignKey('reports.id', ondelete='CASCADE'), nullable=False),
        sa.Column('section_key', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=150), nullable=False),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='INCLUDED'),
        sa.Column('content_json', sa.JSON(), nullable=False),
        sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0')
    )
    op.create_index(op.f('ix_report_sections_report_id'), 'report_sections', ['report_id'], unique=False)

    # 3. report_claims table
    op.create_table(
        'report_claims',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('report_id', sa.String(length=36), sa.ForeignKey('reports.id', ondelete='CASCADE'), nullable=False),
        sa.Column('section_id', sa.String(length=36), sa.ForeignKey('report_sections.id', ondelete='SET NULL'), nullable=True),
        sa.Column('claim_type', sa.String(length=32), nullable=False),
        sa.Column('display_text', sa.Text(), nullable=False),
        sa.Column('structured_value_json', sa.JSON(), nullable=False),
        sa.Column('source_field', sa.String(length=100), nullable=False),
        sa.Column('derivation', sa.Text(), nullable=True),
        sa.Column('dataset_version_id', sa.String(length=36), nullable=True),
        sa.Column('model_id', sa.String(length=36), nullable=True),
        sa.Column('model_version', sa.Integer(), nullable=True),
        sa.Column('validation_status', sa.String(length=32), nullable=False, server_default='UNVERIFIED'),
        sa.Column('validation_metadata_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_report_claims_report_id'), 'report_claims', ['report_id'], unique=False)
    op.create_index(op.f('ix_report_claims_section_id'), 'report_claims', ['section_id'], unique=False)

    # 4. report_claim_evidence table
    op.create_table(
        'report_claim_evidence',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('claim_id', sa.String(length=36), sa.ForeignKey('report_claims.id', ondelete='CASCADE'), nullable=False),
        sa.Column('evidence_id', sa.String(length=36), sa.ForeignKey('evidence_objects.id', ondelete='CASCADE'), nullable=False)
    )
    op.create_index(op.f('ix_report_claim_evidence_claim_id'), 'report_claim_evidence', ['claim_id'], unique=False)
    op.create_index(op.f('ix_report_claim_evidence_evidence_id'), 'report_claim_evidence', ['evidence_id'], unique=False)

    # 5. report_generation_runs table
    op.create_table(
        'report_generation_runs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('report_id', sa.String(length=36), sa.ForeignKey('reports.id', ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(length=32), nullable=False, server_default='RUNNING'),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('duration_ms', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('claims_total', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('claims_verified', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('claims_rejected', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('resource_metrics_json', sa.JSON(), nullable=False)
    )
    op.create_index(op.f('ix_report_generation_runs_report_id'), 'report_generation_runs', ['report_id'], unique=False)

    # 6. report_audit_events table
    op.create_table(
        'report_audit_events',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('report_id', sa.String(length=36), sa.ForeignKey('reports.id', ondelete='CASCADE'), nullable=False),
        sa.Column('event_type', sa.String(length=50), nullable=False),
        sa.Column('actor', sa.String(length=100), nullable=False, server_default='human_user'),
        sa.Column('details_json', sa.JSON(), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False)
    )
    op.create_index(op.f('ix_report_audit_events_report_id'), 'report_audit_events', ['report_id'], unique=False)

def downgrade() -> None:
    op.drop_table('report_audit_events')
    op.drop_table('report_generation_runs')
    op.drop_table('report_claim_evidence')
    op.drop_table('report_claims')
    op.drop_table('report_sections')
    op.drop_table('reports')

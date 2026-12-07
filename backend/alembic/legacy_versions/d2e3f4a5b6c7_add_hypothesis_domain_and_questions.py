"""add hypothesis domain and questions

Revision ID: d2e3f4a5b6c7
Revises: c1d2e3f4a5b6
Create Date: 2026-09-25 21:05:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = 'd2e3f4a5b6c7'
down_revision = 'c1d2e3f4a5b6'
branch_labels = None
depends_on = None

def upgrade() -> None:
    with op.batch_alter_table('hypotheses') as batch_op:
        batch_op.add_column(sa.Column('domain', sa.String(length=50), nullable=True, server_default='general'))
        batch_op.add_column(sa.Column('target_component', sa.String(length=100), nullable=True, server_default='general'))
        batch_op.add_column(sa.Column('unresolved_questions', sa.JSON(), nullable=True, server_default='[]'))

def downgrade() -> None:
    with op.batch_alter_table('hypotheses') as batch_op:
        batch_op.drop_column('unresolved_questions')
        batch_op.drop_column('target_component')
        batch_op.drop_column('domain')

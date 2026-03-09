"""add_subscription_system

Revision ID: 20260301_120000
Revises: 20260212_210300
Create Date: 2026-03-01 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '20260301_120000'
down_revision: Union[str, None] = '20260212_210300'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Platform subscription table (singleton)
    op.create_table(
        'platform_subscription',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('start_date', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('end_date', sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column('updated_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('updated_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(['updated_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    # Activation codes table
    op.create_table(
        'activation_codes',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('code', sa.Text(), nullable=False),
        sa.Column('period_months', sa.Integer(), nullable=False),
        sa.Column('is_used', sa.Boolean(), server_default='false', nullable=True),
        sa.Column('used_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('created_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(['created_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_index('idx_activation_codes_code', 'activation_codes', ['code'], unique=True)

    # Seed a default subscription: now → now + 3 months
    op.execute("""
        INSERT INTO platform_subscription (start_date, end_date)
        VALUES (NOW(), NOW() + INTERVAL '3 months')
    """)


def downgrade() -> None:
    op.drop_index('idx_activation_codes_code', table_name='activation_codes')
    op.drop_table('activation_codes')
    op.drop_table('platform_subscription')

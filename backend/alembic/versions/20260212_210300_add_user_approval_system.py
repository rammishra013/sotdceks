"""add_user_approval_system

Revision ID: 20260212_210300
Revises:
Create Date: 2026-02-12 21:03:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '20260212_210300'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add approval columns to users table
    op.add_column('users', sa.Column('approval_status', sa.Text(), server_default='approved', nullable=True))
    op.add_column('users', sa.Column('approved_by', postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column('users', sa.Column('approved_at', sa.TIMESTAMP(timezone=True), nullable=True))

    # Create foreign key for approved_by
    op.create_foreign_key(
        'fk_users_approved_by',
        'users', 'users',
        ['approved_by'], ['id']
    )

    # Create user_access_requests table
    op.create_table(
        'user_access_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('requested_role', sa.Text(), nullable=False),
        sa.Column('justification', sa.Text(), nullable=True),
        sa.Column('status', sa.Text(), server_default='pending', nullable=True),
        sa.Column('reviewed_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('reviewed_at', sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.TIMESTAMP(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['reviewed_by'], ['users.id']),
        sa.PrimaryKeyConstraint('id')
    )

    # Create indexes
    op.create_index('idx_access_requests_status', 'user_access_requests', ['status', 'created_at'])
    op.create_index('idx_access_requests_user', 'user_access_requests', ['user_id'])

    # Update existing users to 'approved' status with current timestamp
    op.execute("""
        UPDATE users
        SET approval_status = 'approved',
            is_active = TRUE,
            approved_at = NOW()
        WHERE email_verified = TRUE
    """)


def downgrade() -> None:
    # Drop indexes
    op.drop_index('idx_access_requests_user', table_name='user_access_requests')
    op.drop_index('idx_access_requests_status', table_name='user_access_requests')

    # Drop user_access_requests table
    op.drop_table('user_access_requests')

    # Drop foreign key and columns from users
    op.drop_constraint('fk_users_approved_by', 'users', type_='foreignkey')
    op.drop_column('users', 'approved_at')
    op.drop_column('users', 'approved_by')
    op.drop_column('users', 'approval_status')

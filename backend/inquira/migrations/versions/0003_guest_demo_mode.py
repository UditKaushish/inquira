"""guest demo mode

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05 23:40:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0003'
down_revision: str | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Plain ADD COLUMNs: batch mode keeps them as in-place ALTERs on SQLite (no table rebuild).
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('guest_expires_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('guest_questions', sa.Integer(), server_default='0', nullable=False))

    op.create_table('guest_usage',
    sa.Column('day', sa.String(length=10), nullable=False),
    sa.Column('scope', sa.String(length=64), nullable=False),
    sa.Column('questions', sa.Integer(), server_default='0', nullable=False),
    sa.Column('sessions', sa.Integer(), server_default='0', nullable=False),
    sa.PrimaryKeyConstraint('day', 'scope')
    )


def downgrade() -> None:
    op.drop_table('guest_usage')
    # Guest accounts have no meaning without these columns; remove them (their conversations cascade).
    op.execute("DELETE FROM users WHERE role = 'guest'")
    # Not batch mode: on SQLite that would rebuild `users`, and dropping the old table with foreign keys
    # on cascades into conversations and messages. A native DROP COLUMN (SQLite 3.35+, Postgres) is safe.
    op.drop_column('users', 'guest_questions')
    op.drop_column('users', 'guest_expires_at')

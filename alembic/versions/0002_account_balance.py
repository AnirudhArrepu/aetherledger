"""Persist current account balances for atomic overdraft checks.

Revision ID: 0002_account_balance
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa


revision = "0002_account_balance"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "accounts",
        sa.Column("balance", sa.Numeric(), nullable=False, server_default="0"),
    )
    op.execute(
        """
        UPDATE accounts AS account
        SET balance = COALESCE(
            (
                SELECT SUM(entry.amount)
                FROM ledger_entries AS entry
                WHERE entry.account_id = account.id
                  AND entry.currency = account.currency
            ),
            10000
        )
        """
    )


def downgrade():
    op.drop_column("accounts", "balance")

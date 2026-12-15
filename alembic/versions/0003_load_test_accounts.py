"""Seed funded accounts for local load testing.

Revision ID: 0003_load_test_accounts
Revises: 0002_account_balance
"""
from alembic import op
import sqlalchemy as sa


revision = "0003_load_test_accounts"
down_revision = "0002_account_balance"
branch_labels = None
depends_on = None

ACCOUNT_COUNT = 500
OPENING_BALANCE = 10000
SEED_TX_ID = "load-test-opening-0003"


def upgrade():
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            INSERT INTO accounts (id, name, currency, overdraft_limit, balance)
            SELECT account_id, 'Load Test Account ' || account_id, 'USD', 0, 0
            FROM generate_series(1, :account_count) AS accounts_to_seed(account_id)
            ON CONFLICT (id) DO NOTHING
            """
        ),
        {"account_count": ACCOUNT_COUNT},
    )

    mismatched_account = connection.execute(
        sa.text(
            """
            SELECT id
            FROM accounts
            WHERE id BETWEEN 1 AND :account_count
              AND currency <> 'USD'
            ORDER BY id
            LIMIT 1
            """
        ),
        {"account_count": ACCOUNT_COUNT},
    ).scalar()
    if mismatched_account is not None:
        raise RuntimeError(
            f"load-test account {mismatched_account} must use USD"
        )

    sequence_name = connection.execute(
        sa.text("SELECT pg_get_serial_sequence('accounts', 'id')")
    ).scalar_one()
    next_sequence_value = connection.execute(
        sa.text("SELECT nextval(CAST(:sequence_name AS regclass))"),
        {"sequence_name": sequence_name},
    ).scalar_one()
    max_account_id = connection.execute(
        sa.text("SELECT COALESCE(MAX(id), 0) FROM accounts")
    ).scalar_one()
    offset_account_id = max(next_sequence_value, max_account_id + 1)

    total_opening_balance = ACCOUNT_COUNT * OPENING_BALANCE
    connection.execute(
        sa.text(
            """
            INSERT INTO accounts (id, name, currency, overdraft_limit, balance)
            VALUES (:id, 'Load Test Opening Balance Offset', 'USD', :limit, 0)
            """
        ),
        {"id": offset_account_id, "limit": total_opening_balance},
    )
    connection.execute(
        sa.text("SELECT setval(CAST(:sequence_name AS regclass), :value, true)"),
        {"sequence_name": sequence_name, "value": offset_account_id},
    )

    connection.execute(
        sa.text(
            """
            INSERT INTO ledger_entries (account_id, currency, amount, metadata, tx_id)
            SELECT id, 'USD', CAST(:opening_balance AS numeric),
                   '{"base_currency":"USD","purpose":"load_test_seed"}'::json,
                   :tx_id
            FROM accounts
            WHERE id BETWEEN 1 AND :account_count
            UNION ALL
            SELECT CAST(:offset_id AS integer), 'USD',
                   CAST(:offset_amount AS numeric),
                   '{"base_currency":"USD","purpose":"load_test_seed"}'::json,
                   :tx_id
            """
        ),
        {
            "opening_balance": OPENING_BALANCE,
            "account_count": ACCOUNT_COUNT,
            "offset_id": offset_account_id,
            "offset_amount": -total_opening_balance,
            "tx_id": SEED_TX_ID,
        },
    )

    connection.execute(
        sa.text(
            """
            UPDATE accounts
            SET balance = balance + :opening_balance
            WHERE id BETWEEN 1 AND :account_count
            """
        ),
        {
            "opening_balance": OPENING_BALANCE,
            "account_count": ACCOUNT_COUNT,
        },
    )
    connection.execute(
        sa.text(
            """
            UPDATE accounts
            SET balance = balance - :amount
            WHERE id = :offset_id
            """
        ),
        {"amount": total_opening_balance, "offset_id": offset_account_id},
    )


def downgrade():
    return

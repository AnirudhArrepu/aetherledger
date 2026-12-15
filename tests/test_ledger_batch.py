from decimal import Decimal
from types import SimpleNamespace

from app.ledger.engine import (
    TransactionCommand,
    TransactionEntry,
    plan_transaction_batch,
)


def test_batch_checks_running_balance_in_request_order():
    accounts = {
        1: SimpleNamespace(
            id=1,
            currency="USD",
            balance=Decimal("100"),
            overdraft_limit=Decimal("0"),
        ),
        2: SimpleNamespace(
            id=2,
            currency="USD",
            balance=Decimal("0"),
            overdraft_limit=Decimal("0"),
        ),
        3: SimpleNamespace(
            id=3,
            currency="USD",
            balance=Decimal("0"),
            overdraft_limit=Decimal("0"),
        ),
        4: SimpleNamespace(
            id=4,
            currency="USD",
            balance=Decimal("100"),
            overdraft_limit=Decimal("0"),
        ),
    }
    commands = [
        TransactionCommand(
            "tx-1",
            [
                TransactionEntry(1, "USD", Decimal("-30")),
                TransactionEntry(2, "USD", Decimal("30")),
            ],
            "USD",
        ),
        TransactionCommand(
            "tx-2",
            [
                TransactionEntry(1, "USD", Decimal("-40")),
                TransactionEntry(3, "USD", Decimal("40")),
            ],
            "USD",
        ),
        TransactionCommand(
            "tx-3",
            [
                TransactionEntry(1, "USD", Decimal("-50")),
                TransactionEntry(4, "USD", Decimal("50")),
            ],
            "USD",
        ),
        TransactionCommand(
            "tx-4",
            [
                TransactionEntry(4, "USD", Decimal("-20")),
                TransactionEntry(1, "USD", Decimal("20")),
            ],
            "USD",
        ),
    ]

    outcomes, accepted, balances = plan_transaction_batch(commands, accounts)

    assert outcomes[0:2] == ["tx-1", "tx-2"]
    assert isinstance(outcomes[2], ValueError)
    assert str(outcomes[2]) == "would overdraft account 1"
    assert outcomes[3] == "tx-4"
    assert [command.tx_id for command in accepted] == ["tx-1", "tx-2", "tx-4"]
    assert balances[1] == Decimal("50")
    assert balances[4] == Decimal("80")

import asyncio
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, List, Optional, Tuple, Union

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.db.models import Account, LedgerEntry, OutboxEvent, get_session


@dataclass
class TransactionEntry:
    account_id: int
    currency: str
    amount: Decimal


@dataclass
class TransactionCommand:
    tx_id: str
    entries: List[TransactionEntry]
    base_currency: str


TransactionOutcome = Union[str, ValueError]


def validate_transaction(entries: List[TransactionEntry]):
    if sum((entry.amount for entry in entries), Decimal(0)) != 0:
        raise ValueError("Transaction entries do not sum to zero")


def plan_transaction_batch(
    commands: List[TransactionCommand], accounts: Dict[int, Account]
) -> Tuple[List[TransactionOutcome], List[TransactionCommand], Dict[int, Decimal]]:
    balances = {
        account_id: Decimal(account.balance or 0)
        for account_id, account in accounts.items()
    }
    outcomes: List[Optional[TransactionOutcome]] = [None] * len(commands)
    accepted: List[TransactionCommand] = []

    for index, command in enumerate(commands):
        if sum((entry.amount for entry in command.entries), Decimal(0)) != 0:
            outcomes[index] = ValueError("Transaction entries do not sum to zero")
            continue

        deltas: Dict[int, Decimal] = {}
        error = None
        for entry in command.entries:
            account = accounts.get(entry.account_id)
            if account is None:
                error = ValueError(f"account {entry.account_id} not found")
                break
            if entry.currency != account.currency:
                error = ValueError(f"currency does not match account {entry.account_id}")
                break
            deltas[entry.account_id] = (
                deltas.get(entry.account_id, Decimal(0)) + entry.amount
            )

        if error is None:
            for account_id, delta in deltas.items():
                account = accounts[account_id]
                overdraft_limit = Decimal(account.overdraft_limit or 0)
                if balances[account_id] + delta < -overdraft_limit:
                    error = ValueError(f"would overdraft account {account_id}")
                    break

        if error is not None:
            outcomes[index] = error
            continue

        for account_id, delta in deltas.items():
            balances[account_id] += delta
        accepted.append(command)
        outcomes[index] = command.tx_id

    return [outcome for outcome in outcomes if outcome is not None], accepted, balances


async def process_transaction_batch(
    commands: List[TransactionCommand],
) -> List[TransactionOutcome]:
    if not commands:
        return []

    account_ids = sorted(
        {entry.account_id for command in commands for entry in command.entries}
    )
    Session = get_session()
    attempt = 0

    while True:
        attempt += 1
        try:
            async with Session() as session:
                async with session.begin():
                    if account_ids:
                        result = await session.execute(
                            select(Account)
                            .where(Account.id.in_(account_ids))
                            .order_by(Account.id)
                            .with_for_update()
                        )
                        account_rows = result.scalars().all()
                    else:
                        account_rows = []

                    accounts = {account.id: account for account in account_rows}
                    outcomes, accepted, balances = plan_transaction_batch(
                        commands, accounts
                    )

                    for account_id, balance in balances.items():
                        account = accounts[account_id]
                        if account.balance != balance:
                            account.balance = balance

                    ledger_rows = []
                    outbox_rows = []
                    for command in accepted:
                        ledger_rows.extend(
                            LedgerEntry(
                                account_id=entry.account_id,
                                currency=entry.currency,
                                amount=entry.amount,
                                tx_id=command.tx_id,
                                entry_metadata={"base_currency": command.base_currency},
                            )
                            for entry in command.entries
                        )
                        serializable_entries = [
                            {
                                "account_id": int(entry.account_id),
                                "currency": entry.currency,
                                "amount": str(entry.amount),
                            }
                            for entry in command.entries
                        ]
                        outbox_rows.append(
                            OutboxEvent(
                                tx_id=command.tx_id,
                                payload={
                                    "tx_id": command.tx_id,
                                    "entries": serializable_entries,
                                },
                            )
                        )

                    session.add_all(ledger_rows)
                    session.add_all(outbox_rows)
            return outcomes
        except DBAPIError as error:
            original = getattr(error, "orig", None)
            sqlstate = getattr(original, "sqlstate", None) or getattr(
                original, "pgcode", None
            )
            if sqlstate != "40001" or attempt >= 5:
                raise
            await asyncio.sleep(0.1 * (2 ** (attempt - 1)))


async def process_transaction(entries: List[TransactionEntry], base_currency: str) -> str:
    validate_transaction(entries)
    command = TransactionCommand(
        tx_id=str(uuid.uuid4()),
        entries=entries,
        base_currency=base_currency,
    )
    outcome = (await process_transaction_batch([command]))[0]
    if isinstance(outcome, ValueError):
        raise outcome
    return outcome

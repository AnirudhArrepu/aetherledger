import asyncio
from decimal import Decimal

import app.ledger.batcher as batcher_module
from app.ledger.batcher import TransactionBatcher
from app.ledger.engine import TransactionEntry


async def test_batcher_submits_requests_as_one_batch(monkeypatch):
    batches = []

    async def fake_process_transaction_batch(commands):
        batches.append(commands)
        return [command.tx_id for command in commands]

    monkeypatch.setattr(
        batcher_module, "process_transaction_batch", fake_process_transaction_batch
    )
    batcher = TransactionBatcher(
        max_batch_size=3,
        wait_ms=100,
        worker_count=1,
        queue_size=3,
    )
    await batcher.start()

    entries = [
        TransactionEntry(1, "USD", Decimal("1")),
        TransactionEntry(2, "USD", Decimal("-1")),
    ]
    results = await asyncio.gather(
        *(batcher.submit(entries, "USD") for _ in range(3))
    )
    await batcher.close()

    assert len(batches) == 1
    assert len(batches[0]) == 3
    assert results == [command.tx_id for command in batches[0]]

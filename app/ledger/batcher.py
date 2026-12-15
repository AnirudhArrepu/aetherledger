import asyncio
import logging
import uuid
from dataclasses import dataclass
from typing import List

from app.ledger.engine import (
    TransactionCommand,
    TransactionEntry,
    TransactionOutcome,
    process_transaction_batch,
    validate_transaction,
)


logger = logging.getLogger(__name__)


@dataclass
class _QueuedTransaction:
    command: TransactionCommand
    future: asyncio.Future


class TransactionBatcher:
    def __init__(
        self,
        max_batch_size: int,
        wait_ms: float,
        worker_count: int,
        queue_size: int,
    ):
        if max_batch_size < 1:
            raise ValueError("max_batch_size must be positive")
        if wait_ms < 0:
            raise ValueError("wait_ms cannot be negative")
        if worker_count < 1:
            raise ValueError("worker_count must be positive")
        if queue_size < 1:
            raise ValueError("queue_size must be positive")
        self.max_batch_size = max_batch_size
        self.wait_seconds = wait_ms / 1000
        self.worker_count = worker_count
        self.queue = asyncio.Queue(maxsize=queue_size)
        self.tasks: List[asyncio.Task] = []
        self.started = False
        self.closing = False

    async def start(self):
        if self.started:
            return
        self.started = True
        self.tasks = [
            asyncio.create_task(self._run_worker())
            for _ in range(self.worker_count)
        ]

    async def submit(
        self, entries: List[TransactionEntry], base_currency: str
    ) -> str:
        if not self.started or self.closing:
            raise RuntimeError("transaction batcher is not accepting requests")
        validate_transaction(entries)

        loop = asyncio.get_running_loop()
        future = loop.create_future()
        command = TransactionCommand(
            tx_id=str(uuid.uuid4()),
            entries=entries,
            base_currency=base_currency,
        )
        await self.queue.put(_QueuedTransaction(command=command, future=future))
        return await future

    async def close(self):
        if not self.started or self.closing:
            return
        self.closing = True
        await self.queue.join()
        for _ in self.tasks:
            await self.queue.put(None)
        await asyncio.gather(*self.tasks)
        self.started = False

    async def _run_worker(self):
        while True:
            first = await self.queue.get()
            if first is None:
                self.queue.task_done()
                return

            batch = [first]
            deadline = asyncio.get_running_loop().time() + self.wait_seconds
            while len(batch) < self.max_batch_size:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    break
                try:
                    item = await asyncio.wait_for(self.queue.get(), timeout=remaining)
                except asyncio.TimeoutError:
                    break
                if item is None:
                    self.queue.task_done()
                    break
                batch.append(item)

            try:
                outcomes = await process_transaction_batch(
                    [item.command for item in batch]
                )
                if len(outcomes) != len(batch):
                    raise RuntimeError("transaction batch returned an invalid result count")
                self._resolve(batch, outcomes)
            except Exception as error:
                logger.exception("transaction batch failed")
                self._reject(batch, error)
            finally:
                for _ in batch:
                    self.queue.task_done()

    @staticmethod
    def _resolve(
        batch: List[_QueuedTransaction], outcomes: List[TransactionOutcome]
    ):
        for item, outcome in zip(batch, outcomes):
            if item.future.done():
                continue
            if isinstance(outcome, Exception):
                item.future.set_exception(outcome)
            else:
                item.future.set_result(outcome)

    @staticmethod
    def _reject(batch: List[_QueuedTransaction], error: Exception):
        for item in batch:
            if not item.future.done():
                item.future.set_exception(error)

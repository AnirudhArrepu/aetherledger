from contextlib import asynccontextmanager

from fastapi import FastAPI
from app.api.routes import router as api_router
from app.core.config import settings
from app.idempotency.middleware import IdempotencyMiddleware
from app.ledger.batcher import TransactionBatcher
from app.ratelimit.middleware import RateLimitMiddleware

import logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    batcher = TransactionBatcher(
        max_batch_size=settings.TX_BATCH_MAX_SIZE,
        wait_ms=settings.TX_BATCH_WAIT_MS,
        worker_count=settings.TX_BATCH_WORKERS,
        queue_size=settings.TX_BATCH_QUEUE_SIZE,
    )
    await batcher.start()
    app.state.transaction_batcher = batcher
    try:
        yield
    finally:
        await batcher.close()


app = FastAPI(lifespan=lifespan)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(IdempotencyMiddleware)
app.include_router(api_router)

logging.basicConfig(level=10, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

@app.get("/health")
def health():
    return {"status": "healthy"}

from fastapi import FastAPI
from app.api.routes import router as api_router
from app.core.config import settings
from app.idempotency.middleware import IdempotencyMiddleware
from app.ratelimit.middleware import RateLimitMiddleware

import logging

app = FastAPI()

app.add_middleware(RateLimitMiddleware)
app.add_middleware(IdempotencyMiddleware)
app.include_router(api_router)

logging.basicConfig(level=10, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

@app.get("/health")
def health():
    return {"status": "healthy"}

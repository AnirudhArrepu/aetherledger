### what
AetherLedger is a backend engine for building financial systems
where correctness, consistency and idempotency matter.

It provides:

- Double-entry accounting
- Multi-currency ledgers
- Immutable ledger entries
- Deterministic balance projections
- FX conversion routing
- Idempotent transaction processing
- Distributed rate limiting
- Transactional outbox + webhook delivery

### how to run (quick)
-` docker-compose up --build `
- api: http://localhost:8000

or locally
- pip install -r requirements.txt
- set DATABASE_URL and REDIS_URL in app/core/config.py or env
- run `alembic upgrade head` to apply schema migrations
- The Alembic load-test migration creates or tops up USD accounts 1–500 with balanced $10,000 opening postings. This fixture migration is for development/load testing only; do not apply it to production databases.
- Transactions are synchronously micro-batched per API process: up to `TX_BATCH_MAX_SIZE` requests or `TX_BATCH_WAIT_MS`, with `TX_BATCH_WORKERS` writers. Each request receives its result only after the database commit.
- Postgres uses a per-process SQLAlchemy pool: `DB_POOL_SIZE=40`, `DB_MAX_OVERFLOW=10` (up to 50 connections per process). Keep the combined maximum across API and worker processes below Postgres `max_connections`.
- The rate-limit and idempotency middlewares each use a blocking Redis pool capped at `REDIS_MAX_CONNECTIONS` (50 per pool by default).
- make sure DB tables exist (accounts, ledger_entries, outbox_events, balance_snapshots)
- run: `uvicorn app.main:app --reload`
- worker:` python -m app.outbox.worker`

### snapshotting (basics)
- we use balance_snapshots + projection.
- create snapshots regularly (cron/k8s cronjob). snapshot endpoint example:

 ` curl -X POST "http://localhost:8000/api/admin/snapshot?account_id=42" -H "Authorization: ******"`

- crontab example (every 5m):

 ``` */5 * * * * /usr/bin/curl -s -X POST "http://localhost:8000/api/admin/snapshot?account_id=42" -H "Authorization: ******" >/dev/null 2>&1```

notes
- ledger writes must use SERIALIZABLE + retry on serialization failures
- snapshot creation should be atomic/consistent
- idempotency: concurrent in-flight duplicates return 409 by default
- rate limiter: sliding-window via Redis Lua script

tests
- pytest


### load tests
- write heavy database. the metrics below are noting the change in concurrent users while keeping p99 consistent

| version | rps | p99 (ms) | concurrent 
|---------|-----|-----|-----|
| v1 8c8d485     | 640.62| 419.56| 10|
| v2 fc14dbe| 636.60 | 36.30 | 10|
| v3 5ca3677| 733.92| 283.40 | 100|
| v4 302ccb2| 701.24 | 1327.12 | 10000 |

- transactions sharing accounts have been batched: the writer locks accounts in ID order and checks each request against the running balance before writing accepted ledger entries and outbox events atomically
- major milestone: p99 drops from 10s to 1.3s for 10000 concurrent users after transactional batching 


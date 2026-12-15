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
- The rate-limit and idempotency middlewares each use a blocking Redis pool capped at 100 connections (200 total per API process by default). Set `REDIS_MAX_CONNECTIONS` to tune this for your Redis `maxclients` and number of API processes.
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

| version | rps | p99 (ms) |
|---------|-----|-----|
| v1 8c8d485     | 640.62| 419.56|
| v2 | | |


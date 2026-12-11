# Wiremit Transfers Service (v1)

A small transfers API: customers send USD to saved recipients. The fee is **3% of the amount, minimum USD 2.00**.
The customer pays amount + fee. Amounts must be between USD 10 and 1,000.

**Stack:** Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL 16, Docker, GitHub Actions.

## Where I focused, and why
**Backend and data.** I want to work in backend, so I put most of my time into correctness of money and state:
- `NUMERIC(12,2)` / `Decimal` everywhere, never floats.
- The database enforces the rules, not just the API: CHECK constraints on status, amount range and
  `total = amount + fee`, and a **composite foreign key** `(recipient_id, customer_id)` so a transfer to
  someone else's recipient is impossible even if the API had a bug.
- `POST /transfers` is **idempotent** when the client sends an `Idempotency-Key` header (see below).
- Cancelling is one conditional `UPDATE ... WHERE status = 'PENDING'`, so two simultaneous requests
  can't both succeed.

## Start the service

### With Docker
```bash
cp .env.example .env          # then set DB_PASSWORD in .env
docker compose up --build     # API at http://localhost:8000, interactive docs at /docs
```
The database loads `db/schema.sql` and then `db/seed.sql` automatically on first start.
To reset to a clean database: `docker compose down -v`.

### Without Docker
You need Python 3.12 and PostgreSQL installed. Windows commands are shown first, macOS/Linux in [brackets]:
```bash
# 1. create the database once (use the postgres password you chose at install)
psql -U postgres -c "CREATE USER wiremit PASSWORD 'your-password'"
psql -U postgres -c "CREATE DATABASE wiremit OWNER wiremit"

# 2. create the tables, add the sample data
psql -U wiremit -d wiremit -f db/schema.sql
psql -U wiremit -d wiremit -f db/seed.sql

# 3. settings: copy .env.example to .env and set DB_PASSWORD to your-password
copy .env.example .env            # [cp .env.example .env]

# 4. install and run
python -m venv .venv
.venv\Scripts\activate            # [source .venv/bin/activate]
pip install -r requirements.txt
uvicorn app.main:app --reload     # API at http://localhost:8000, docs at /docs
```
Run the three queries: `psql -U wiremit -d wiremit -f db/queries.sql`
(or paste them into pgAdmin's Query Tool).

A hosted PostgreSQL also works: set `DATABASE_URL` in `.env` to its connection string, run `schema.sql` and
`seed.sql` against it, and skip steps 1 and 2.

### Try it
```bash
curl localhost:8000/health
curl -X POST localhost:8000/transfers -H 'content-type: application/json' \
     -d '{"customerId":1,"recipientId":1,"amount":100}'
curl -X POST localhost:8000/transfers -H 'content-type: application/json' \
     -d '{"customerId":1,"recipientId":1,"amount":5}'          # 400: amount out of range
curl -X PATCH localhost:8000/transfers/2/cancel                # seeded PENDING transfer
curl "localhost:8000/customers/1/transfers?status=PENDING"
```

## Run the tests
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest -q
```
Tests use an in-memory SQLite database, so they need no Postgres. CI (`.github/workflows/ci.yml`) runs them on
every push, and a second job starts the full `docker compose` stack and calls the API to prove the Docker setup works.

## API
| Endpoint | Behaviour |
|---|---|
| `GET /health` | `{"status":"ok"}`; 503 if the database is unreachable |
| `POST /transfers` | body `customerId, recipientId, amount` → 201 with fee/total, status `PENDING`; 400 on invalid input |
| `GET /transfers/{id}` | the transfer, or 404 |
| `PATCH /transfers/{id}/cancel` | cancels a PENDING transfer; 409 otherwise; 404 if missing |
| `GET /customers/{id}/transfers` | newest first, optional `?status=`; 404 for unknown customer, 400 for bad status |

All errors look like `{"error": "..."}`.

### Idempotency (safe retries)
Send `Idempotency-Key: <any unique string, max 100 chars>` on `POST /transfers`. If the network drops and the
client retries with the same key, no second transfer is created.
- First request: `201` and the new transfer.
- Retry with the same key and body: `200`, the *original* transfer, header `Idempotent-Replayed: true`.
- Same key but a different body: `409`.
- Keys are scoped per customer. A request that fails validation does not consume its key.
- Concurrent duplicates are handled by a `UNIQUE (customer_id, idempotency_key)` constraint: the database lets one
  insert win and the others return the winner's transfer. Checked with 10 simultaneous requests on PostgreSQL:
  one `201`, nine `200`, one row.
- The header is optional; without it every request creates a new transfer.

## Task 2: what was wrong with the fee function
1. Rate was `0.3` (30%), should be `0.03` (3%).
2. `fee == 2` compares instead of assigning, so the minimum never applied.
3. `round(fee)` rounds to whole dollars; fees need cents.
4. Floats are inexact for money; now `Decimal` with round-half-up to cents.
5. No validation of bad input (zero, negative, NaN, infinity).

## Assumptions
- Unknown customer, or a recipient that doesn't belong to the customer, returns **400** (invalid input),
  with the same message for "missing" and "belongs to someone else" so recipients aren't leaked.
- Amounts with more than 2 decimal places are rejected rather than silently rounded.
- Money is returned as strings (`"103.00"`) to avoid JSON float rounding.
- Query (b) counts only `PENDING` and `PAID` transfers, since FAILED/CANCELLED moved no money.
- Seed dates are relative to `now()` so queries (a) and (b) always have rows.
- No authentication in v1.

## Not finished / what I'd do next
- No web or mobile UI (API only).
- Run the API tests against real PostgreSQL in CI (a `postgres` service container) instead of SQLite.
- Database migrations (Alembic) instead of init scripts.
- Authentication.
- Expire old idempotency keys (e.g. after 24h) instead of keeping them forever.
- Pagination on the list endpoint; structured logging.

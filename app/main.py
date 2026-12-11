import hashlib

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from .db import get_db
from .fees import calculate_fee
from .models import STATUSES, Customer, Recipient, Transfer
from .schemas import TransferCreate, TransferOut

app = FastAPI(title="Wiremit Transfers Service", version="0.1.0")


@app.exception_handler(RequestValidationError)
async def validation_to_400(_: Request, exc: RequestValidationError):
    """The brief asks for 400 (FastAPI's default is 422) with a clear message."""
    details = []
    for err in exc.errors():
        field = ".".join(str(p) for p in err["loc"] if p != "body")
        msg = err["msg"].removeprefix("Value error, ")
        details.append({"field": field, "message": msg})
    summary = "; ".join(
        d["message"] if (not d["field"] or d["field"] in d["message"]) else f"{d['field']}: {d['message']}"
        for d in details
    )
    return JSONResponse(status_code=400, content={"error": summary, "details": details})


@app.exception_handler(StarletteHTTPException)
async def http_error_shape(_: Request, exc: StarletteHTTPException):
    """One error shape everywhere: {"error": "..."}."""
    return JSONResponse(status_code=exc.status_code, content={"error": str(exc.detail)})


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="database unreachable")
    return {"status": "ok"}


def _fingerprint(body: TransferCreate) -> str:
    """Hash of what the client asked for, so a reused key with a different request is detectable."""
    raw = f"{body.customer_id}|{body.recipient_id}|{body.amount}"
    return hashlib.sha256(raw.encode()).hexdigest()


def _replay(db: Session, customer_id: int, key: str, fingerprint: str, response: Response):
    """Return the transfer already created for this key, or None if the key is unused."""
    existing = db.scalar(
        select(Transfer).where(Transfer.customer_id == customer_id, Transfer.idempotency_key == key)
    )
    if existing is None:
        return None
    if existing.request_hash != fingerprint:
        raise HTTPException(409, "this Idempotency-Key was already used with a different request")
    response.status_code = 200  # not 201: nothing new was created
    response.headers["Idempotent-Replayed"] = "true"
    return existing


@app.post("/transfers", response_model=TransferOut, status_code=201)
def create_transfer(
    body: TransferCreate,
    response: Response,
    idempotency_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    key = None
    if idempotency_key is not None:
        key = idempotency_key.strip()
        if not key or len(key) > 100:
            raise HTTPException(400, "Idempotency-Key must be between 1 and 100 characters")
    fingerprint = _fingerprint(body)

    if key:
        replayed = _replay(db, body.customer_id, key, fingerprint, response)
        if replayed:
            return replayed

    if db.get(Customer, body.customer_id) is None:
        raise HTTPException(400, f"customer {body.customer_id} does not exist")
    recipient = db.get(Recipient, body.recipient_id)
    if recipient is None or recipient.customer_id != body.customer_id:
        # same message for "missing" and "someone else's" so we don't leak other customers' recipients
        raise HTTPException(
            400, f"recipient {body.recipient_id} does not exist for customer {body.customer_id}"
        )
    fee = calculate_fee(body.amount)
    transfer = Transfer(
        customer_id=body.customer_id,
        recipient_id=body.recipient_id,
        amount=body.amount,
        fee=fee,
        total=body.amount + fee,
        status="PENDING",
        idempotency_key=key,
        request_hash=fingerprint if key else None,
    )
    db.add(transfer)
    try:
        db.commit()
    except IntegrityError:
        # Two requests with the same key arrived at the same moment and the UNIQUE
        # constraint let only one in. The loser returns the winner's transfer.
        db.rollback()
        replayed = _replay(db, body.customer_id, key, fingerprint, response) if key else None
        if replayed:
            return replayed
        raise
    db.refresh(transfer)
    return transfer


@app.get("/transfers/{transfer_id}", response_model=TransferOut)
def get_transfer(transfer_id: int, db: Session = Depends(get_db)):
    transfer = db.get(Transfer, transfer_id)
    if transfer is None:
        raise HTTPException(404, f"transfer {transfer_id} not found")
    return transfer


@app.patch("/transfers/{transfer_id}/cancel", response_model=TransferOut)
def cancel_transfer(transfer_id: int, db: Session = Depends(get_db)):
    # Single conditional UPDATE: if two cancels (or a cancel and a payment) race,
    # only one can win, because the WHERE clause re-checks the status atomically.
    result = db.execute(
        update(Transfer)
        .where(Transfer.id == transfer_id, Transfer.status == "PENDING")
        .values(status="CANCELLED")
    )
    db.commit()
    transfer = db.get(Transfer, transfer_id)
    if transfer is None:
        raise HTTPException(404, f"transfer {transfer_id} not found")
    if result.rowcount == 0:
        raise HTTPException(409, f"only PENDING transfers can be cancelled (this one is {transfer.status})")
    db.refresh(transfer)
    return transfer


@app.get("/customers/{customer_id}/transfers", response_model=list[TransferOut])
def list_customer_transfers(customer_id: int, status: str | None = None, db: Session = Depends(get_db)):
    if status is not None:
        status = status.upper()
        if status not in STATUSES:
            raise HTTPException(400, f"status must be one of {', '.join(STATUSES)}")
    if db.get(Customer, customer_id) is None:
        raise HTTPException(404, f"customer {customer_id} not found")
    query = select(Transfer).where(Transfer.customer_id == customer_id)
    if status:
        query = query.where(Transfer.status == status)
    query = query.order_by(Transfer.created_at.desc(), Transfer.id.desc())
    return db.scalars(query).all()

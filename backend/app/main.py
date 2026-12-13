import csv, io, json, logging, random
from decimal import Decimal
from typing import Annotated
from fastapi import FastAPI, Depends, HTTPException, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field, condecimal
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db, engine, Base, SessionLocal
from .models import *
from .security import hash_pw, check_pw, make_token, current_user, admin_only

class JsonFmt(logging.Formatter):
    def format(self, r): return json.dumps({"ts": self.formatTime(r), "level": r.levelname, "msg": r.getMessage()})
h = logging.StreamHandler(); h.setFormatter(JsonFmt())
log = logging.getLogger("banksphere"); log.addHandler(h); log.setLevel(logging.INFO)

app = FastAPI(title="BankSphere API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS.split(","), allow_methods=["*"], allow_headers=["*"])
Amount = condecimal(gt=Decimal("0"), max_digits=14, decimal_places=2)
CASH = "SYSTEM-CASH"

@app.on_event("startup")
def seed():
    Base.metadata.create_all(engine) if settings.DATABASE_URL.startswith("sqlite") else None
    with SessionLocal() as db:
        if not db.scalar(select(Account).where(Account.number == CASH)):
            db.add(Account(number=CASH, is_system=True, type="system")); db.commit()

def audit(db, user_id, action, detail=""):
    db.add(AuditLog(user_id=user_id, action=action, detail=detail[:500]))
    log.info(f"audit action={action} user={user_id}")  # never log secrets

@app.get("/health")
def health(): return {"status": "ok"}
@app.get("/health/ready")
def ready(db: Session = Depends(get_db)):
    db.execute(select(1)); return {"status": "ready"}

class RegisterIn(BaseModel):
    email: EmailStr; password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=2, max_length=120); phone: str = Field("", pattern=r"^\+?\d{0,15}$")
class LoginIn(BaseModel): email: EmailStr; password: str
class ProfileIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120); phone: str = Field("", pattern=r"^\+?\d{0,15}$")

def new_number(db):
    while True:
        n = "BS" + "".join(random.choices("0123456789", k=10))
        if not db.scalar(select(Account).where(Account.number == n)): return n

@app.post("/auth/register", status_code=201)
def register(b: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == b.email.lower())): raise HTTPException(409, "Email already registered")
    u = User(email=b.email.lower(), password_hash=hash_pw(b.password), full_name=b.full_name, phone=b.phone,
             role="admin" if b.email.lower() == settings.ADMIN_EMAIL else "customer")
    db.add(u); db.flush(); audit(db, u.id, "REGISTER"); db.commit()
    return {"id": u.id, "email": u.email}

@app.post("/auth/login")
def login(b: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == b.email.lower()))
    if not u or not check_pw(b.password, u.password_hash):
        audit(db, None, "LOGIN_FAILED"); db.commit(); raise HTTPException(401, "Invalid credentials")
    audit(db, u.id, "LOGIN"); db.commit()
    return {"access_token": make_token(u), "token_type": "bearer", "role": u.role}

@app.get("/me")
def me(u: User = Depends(current_user)): return {"id": u.id, "email": u.email, "full_name": u.full_name, "phone": u.phone, "role": u.role}
@app.put("/me")
def update_me(b: ProfileIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    u.full_name, u.phone = b.full_name, b.phone; audit(db, u.id, "PROFILE_UPDATE"); db.commit(); return {"ok": True}

def acct_out(a): return {"id": a.id, "number": a.number, "type": a.type, "balance": str(a.balance)}
def own_account(db, user, aid):
    a = db.get(Account, aid)
    if not a or a.user_id != user.id: raise HTTPException(404, "Account not found")  # no leakage
    return a

@app.post("/accounts", status_code=201)
def create_account(type: str = Query("savings", pattern="^(savings|current)$"), u: User = Depends(current_user), db: Session = Depends(get_db)):
    a = Account(user_id=u.id, number=new_number(db), type=type); db.add(a); db.flush()
    audit(db, u.id, "ACCOUNT_CREATE", a.number); db.commit(); return acct_out(a)
@app.get("/accounts")
def list_accounts(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return [acct_out(a) for a in db.scalars(select(Account).where(Account.user_id == u.id))]

def post_txn(db, user, key, ttype, desc, legs):
    """legs: [(account_id, 'D'|'C', Decimal)]. Atomic double-entry posting. Balance = credits - debits (liability view)."""
    prior = db.scalar(select(Transaction).where(Transaction.user_id == user.id, Transaction.idempotency_key == key))
    if prior: return prior, True
    if sum(a for _, d, a in legs if d == "D") != sum(a for _, d, a in legs if d == "C"): raise HTTPException(500, "Unbalanced entry")
    try:
        t = Transaction(user_id=user.id, idempotency_key=key, type=ttype, description=desc); db.add(t); db.flush()
        for aid in sorted({l[0] for l in legs}):  # ordered locking avoids deadlocks
            acc = db.execute(select(Account).where(Account.id == aid).with_for_update()).scalar_one()
            for a_id, d, amt in legs:
                if a_id == aid: acc.balance += amt if d == "C" else -amt
            if acc.balance < 0 and not acc.is_system: raise HTTPException(422, "Insufficient funds")
        for a_id, d, amt in legs: db.add(LedgerEntry(transaction_id=t.id, account_id=a_id, direction=d, amount=amt))
        audit(db, user.id, ttype.upper(), f"txn={t.id}"); db.commit(); return t, False
    except IntegrityError:
        db.rollback()
        return db.scalar(select(Transaction).where(Transaction.user_id == user.id, Transaction.idempotency_key == key)), True
    except HTTPException:
        db.rollback(); raise

IdemKey = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=64)]
class MoneyIn(BaseModel): account_id: str; amount: Amount; description: str = Field("", max_length=255)
class TransferIn(BaseModel): from_account_id: str; to_account_number: str = Field(pattern=r"^BS\d{10}$"); amount: Amount; description: str = Field("", max_length=255)
def cash(db): return db.scalar(select(Account).where(Account.number == CASH))

@app.post("/transactions/deposit", status_code=201)
def deposit(b: MoneyIn, key: IdemKey, u: User = Depends(current_user), db: Session = Depends(get_db)):
    a = own_account(db, u, b.account_id)
    t, dup = post_txn(db, u, key, "deposit", b.description, [(cash(db).id, "D", b.amount), (a.id, "C", b.amount)])
    return {"transaction_id": t.id, "duplicate": dup}
@app.post("/transactions/withdraw", status_code=201)
def withdraw(b: MoneyIn, key: IdemKey, u: User = Depends(current_user), db: Session = Depends(get_db)):
    a = own_account(db, u, b.account_id)
    t, dup = post_txn(db, u, key, "withdrawal", b.description, [(a.id, "D", b.amount), (cash(db).id, "C", b.amount)])
    return {"transaction_id": t.id, "duplicate": dup}
@app.post("/transactions/transfer", status_code=201)
def transfer(b: TransferIn, key: IdemKey, u: User = Depends(current_user), db: Session = Depends(get_db)):
    src = own_account(db, u, b.from_account_id)
    dst = db.scalar(select(Account).where(Account.number == b.to_account_number, Account.is_system == False))
    if not dst: raise HTTPException(404, "Destination account not found")
    if dst.id == src.id: raise HTTPException(422, "Cannot transfer to same account")
    t, dup = post_txn(db, u, key, "transfer", b.description, [(src.id, "D", b.amount), (dst.id, "C", b.amount)])
    return {"transaction_id": t.id, "duplicate": dup}

def history(db, aid, q=None, limit=50, offset=0):
    stmt = (select(LedgerEntry, Transaction).join(Transaction, Transaction.id == LedgerEntry.transaction_id)
            .where(LedgerEntry.account_id == aid).order_by(LedgerEntry.id.desc()).limit(limit).offset(offset))
    if q: stmt = stmt.where(or_(Transaction.description.ilike(f"%{q}%"), Transaction.type.ilike(f"%{q}%")))
    return [{"date": e.created_at.isoformat(), "type": t.type, "description": t.description, "direction": e.direction,
             "amount": str(e.amount), "transaction_id": t.id} for e, t in db.execute(stmt)]
@app.get("/accounts/{aid}/transactions")
def txns(aid: str, q: str | None = Query(None, max_length=50), limit: int = Query(50, le=200), offset: int = 0,
         u: User = Depends(current_user), db: Session = Depends(get_db)):
    own_account(db, u, aid); return history(db, aid, q, limit, offset)

@app.get("/accounts/{aid}/statement")
def statement(aid: str, u: User = Depends(current_user), db: Session = Depends(get_db)):
    a = own_account(db, u, aid); buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["date", "type", "description", "direction", "amount"])
    for r in history(db, aid, limit=10000): w.writerow([r["date"], r["type"], r["description"], r["direction"], r["amount"]])
    data = buf.getvalue().encode()
    if settings.S3_BUCKET:
        import boto3
        boto3.client("s3", endpoint_url=settings.S3_ENDPOINT or None).put_object(
            Bucket=settings.S3_BUCKET, Key=f"statements/{u.id}/{a.number}.csv", Body=data, ServerSideEncryption="AES256")
    audit(db, u.id, "STATEMENT_DOWNLOAD", a.number); db.commit()
    return Response(data, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{a.number}.csv"'})

class BenIn(BaseModel): name: str = Field(min_length=2, max_length=120); account_number: str = Field(pattern=r"^BS\d{10}$")
@app.post("/beneficiaries", status_code=201)
def add_ben(b: BenIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    x = Beneficiary(user_id=u.id, name=b.name, account_number=b.account_number); db.add(x); db.flush()
    audit(db, u.id, "BENEFICIARY_ADD", b.account_number); db.commit(); return {"id": x.id}
@app.get("/beneficiaries")
def list_ben(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": x.id, "name": x.name, "account_number": x.account_number} for x in db.scalars(select(Beneficiary).where(Beneficiary.user_id == u.id))]
@app.delete("/beneficiaries/{bid}", status_code=204)
def del_ben(bid: str, u: User = Depends(current_user), db: Session = Depends(get_db)):
    x = db.get(Beneficiary, bid)
    if not x or x.user_id != u.id: raise HTTPException(404, "Not found")
    db.delete(x); audit(db, u.id, "BENEFICIARY_DELETE"); db.commit()

@app.get("/admin/stats")
def stats(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return {"users": db.scalar(select(func.count(User.id))), "accounts": db.scalar(select(func.count(Account.id)).where(Account.is_system == False)),
            "transactions": db.scalar(select(func.count(Transaction.id))),
            "total_deposits": str(db.scalar(select(func.coalesce(func.sum(Account.balance), 0)).where(Account.is_system == False)))}
@app.get("/admin/audit-logs")
def audit_logs(limit: int = Query(100, le=500), _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [{"id": l.id, "user_id": l.user_id, "action": l.action, "detail": l.detail, "at": l.created_at.isoformat()}
            for l in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))]
@app.get("/admin/ledger-check")
def ledger_check(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    d = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(LedgerEntry.direction == "D"))
    c = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(LedgerEntry.direction == "C"))
    return {"debits": str(d), "credits": str(c), "balanced": d == c}

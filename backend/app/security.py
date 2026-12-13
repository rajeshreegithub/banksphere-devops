import bcrypt, jwt
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .models import User
def hash_pw(p: str) -> str: return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()
def check_pw(p: str, h: str) -> bool: return bcrypt.checkpw(p.encode(), h.encode())
def make_token(u: User) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MIN)
    return jwt.encode({"sub": u.id, "role": u.role, "exp": exp}, settings.JWT_SECRET, "HS256")
bearer = HTTPBearer()
def current_user(c=Depends(bearer), db: Session = Depends(get_db)) -> User:
    try: data = jwt.decode(c.credentials, settings.JWT_SECRET, ["HS256"])
    except jwt.PyJWTError: raise HTTPException(401, "Invalid or expired token")
    u = db.get(User, data["sub"])
    if not u: raise HTTPException(401, "Unknown user")
    return u
def admin_only(u: User = Depends(current_user)) -> User:
    if u.role != "admin": raise HTTPException(403, "Admin only")
    return u

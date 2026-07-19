"""Auth router: register, login, current user."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from .. import security
from ..db import get_db
from ..models import User
from ..schemas import Token, UserCreate, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=Token)
def register(body: UserCreate, db: Session = Depends(get_db)) -> Token:
    if db.query(User).filter_by(email=body.email).first():
        raise HTTPException(400, "Email already registered")
    h, s = security.hash_password(body.password)
    user = User(
        email=body.email,
        name=body.name,
        password_hash=h,
        password_salt=s,
        is_admin=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = security.create_access_token(str(user.id))
    return Token(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    user = db.query(User).filter_by(email=form.username).first()
    if not user or not security.verify_password(form.password, user.password_salt, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = security.create_access_token(str(user.id))
    return Token(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(security.get_current_user)) -> UserOut:
    return UserOut.model_validate(user)

import os
from datetime import datetime, timedelta, timezone
from typing import Literal

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import engine

SECRET = os.environ["JWT_SECRET"]
router = APIRouter()
oauth2 = OAuth2PasswordBearer(tokenUrl="login")


class SignupIn(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=64)
    role: Literal["customer", "restaurant", "driver"]  # nobody can sign up as admin


@router.post("/signup", status_code=201)
def signup(data: SignupIn):
    if len(data.password.encode()) > 72:  # bcrypt limit
        raise HTTPException(422, "Password is too long")
    hashed = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    sql = text(
        "INSERT INTO users (name, email, password_hash, role) "
        "VALUES (:name, :email, :hash, :role) RETURNING id, name, email, role"
    )
    params = {"name": data.name, "email": data.email.lower(), "hash": hashed, "role": data.role}
    try:
        with engine.begin() as conn:
            return dict(conn.execute(sql, params).mappings().one())
    except IntegrityError:
        raise HTTPException(409, "Email already registered")


@router.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    sql = text("SELECT id, password_hash FROM users WHERE email = :email")
    with engine.connect() as conn:
        user = conn.execute(sql, {"email": form.username.lower()}).mappings().first()
    try:
        ok = user and bcrypt.checkpw(form.password.encode(), user["password_hash"].encode())
    except ValueError:  # unusable hash or over-long password
        ok = False
    if not ok:
        raise HTTPException(401, "Wrong email or password")
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    token = jwt.encode({"sub": str(user["id"]), "exp": expires}, SECRET, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}


def current_user(token: str = Depends(oauth2)):
    try:
        user_id = int(jwt.decode(token, SECRET, algorithms=["HS256"])["sub"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Please log in again")
    sql = text("SELECT id, name, email, role FROM users WHERE id = :id")
    with engine.connect() as conn:
        user = conn.execute(sql, {"id": user_id}).mappings().first()
    if not user:
        raise HTTPException(401, "Please log in again")
    return dict(user)


def restaurant_user(user: dict = Depends(current_user)):
    if user["role"] != "restaurant":
        raise HTTPException(403, "Only restaurant accounts can do this")
    return user


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user

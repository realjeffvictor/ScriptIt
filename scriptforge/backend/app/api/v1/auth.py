import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.auth import (
    CurrentUserDep,
    DbDep,
    SESSION_COOKIE,
    SESSION_SECONDS,
    create_session_token,
    hash_password,
    hash_reset_token,
    new_reset_token,
    verify_password,
)
from app.core.config import settings
from app.models.phase1 import PasswordResetToken, User

router = APIRouter(prefix="/auth", tags=["authentication"])


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=256)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class ProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class UserRead(BaseModel):
    id: int
    name: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


class ResetRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=10, max_length=256)


def _set_session(response: Response, user: User) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=create_session_token(user.id),
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, response: Response, db: DbDep):
    email = str(body.email).strip().lower()
    if db.query(User.id).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(name=body.name.strip(), email=email, password_hash=hash_password(body.password))
    if not user.name:
        raise HTTPException(status_code=422, detail="Name cannot be blank.")
    db.add(user)
    db.commit()
    db.refresh(user)
    _set_session(response, user)
    return user


@router.post("/login", response_model=UserRead)
def login(body: LoginRequest, response: Response, db: DbDep):
    user = db.query(User).filter(User.email == str(body.email).strip().lower()).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    _set_session(response, user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response):
    response.delete_cookie(
        key=SESSION_COOKIE,
        path="/",
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )


@router.get("/me", response_model=UserRead)
def get_me(user: CurrentUserDep):
    return user


@router.patch("/me", response_model=UserRead)
def update_me(body: ProfileUpdate, user: CurrentUserDep, db: DbDep):
    name = body.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Name cannot be blank.")
    user.name = name
    db.commit()
    db.refresh(user)
    return user


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(body: ResetRequest, db: DbDep):
    if not all((settings.SMTP_HOST, settings.SMTP_FROM_EMAIL)):
        raise HTTPException(
            status_code=503,
            detail=(
                "Password reset email is not configured. Set SMTP_HOST, SMTP_PORT, "
                "SMTP_USERNAME, SMTP_PASSWORD, and SMTP_FROM_EMAIL in backend/.env."
            ),
        )
    user = db.query(User).filter(User.email == str(body.email).strip().lower()).first()
    if user is not None:
        token = new_reset_token()
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_reset_token(token),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            )
        )
        db.commit()
        message = EmailMessage()
        message["Subject"] = "Reset your ScriptForge password"
        message["From"] = settings.SMTP_FROM_EMAIL
        message["To"] = user.email
        message.set_content(
            f"Use this link within 30 minutes to reset your password:\n"
            f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}\n"
            "If you did not request this, you can ignore this email."
        )
        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
                smtp.starttls()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            db.query(PasswordResetToken).filter(
                PasswordResetToken.token_hash == hash_reset_token(token)
            ).delete()
            db.commit()
            raise HTTPException(
                status_code=502,
                detail="Could not send the password reset email. Check the SMTP configuration.",
            ) from exc
    return {"message": "If that account exists, password reset instructions have been sent."}


@router.post("/password-reset/confirm")
def reset_password(body: ResetPasswordRequest, db: DbDep):
    reset = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == hash_reset_token(body.token),
            PasswordResetToken.used.is_(False),
        )
        .first()
    )
    expires_at = reset.expires_at.replace(tzinfo=timezone.utc) if reset else None
    if reset is None or expires_at is None or expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired.")
    user = db.query(User).filter(User.id == reset.user_id).first()
    if user is None:
        raise HTTPException(status_code=400, detail="This password reset link is invalid or expired.")
    user.password_hash = hash_password(body.password)
    reset.used = True
    db.commit()
    return {"message": "Password updated. You can now sign in."}

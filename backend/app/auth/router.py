from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.email import send_otp_email
from app.auth.security import (
    create_access_token,
    generate_otp,
    hash_otp,
    hash_password,
    verify_password,
)
from app.config import get_settings
from app.database import get_db
from app.models import AuthCode, User

router = APIRouter(prefix="/api/auth", tags=["auth"])

OTP_TTL_MINUTES = 10
MAX_OTP_ATTEMPTS = 5


class SignupRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)


class EmailOnlyRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    id: UUID
    email: str
    display_name: str
    is_verified: bool

    model_config = {"from_attributes": True}


def _set_session_cookie(response: Response, user_id: UUID) -> None:
    settings = get_settings()
    token = create_access_token(user_id)
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.jwt_expire_minutes * 60,
        path="/",
    )


async def _issue_otp(db: AsyncSession, user: User, purpose: str) -> str:
    now = datetime.now(timezone.utc)
    await db.execute(
        update(AuthCode)
        .where(
            AuthCode.user_id == user.id,
            AuthCode.purpose == purpose,
            AuthCode.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    code = generate_otp()
    auth_code = AuthCode(
        user_id=user.id,
        purpose=purpose,
        code_hash=hash_otp(code, purpose),
        expires_at=now + timedelta(minutes=OTP_TTL_MINUTES),
    )
    db.add(auth_code)
    await db.commit()
    await send_otp_email(user.email, code, purpose)
    return code


async def _verify_otp_code(db: AsyncSession, user: User, purpose: str, code: str) -> None:
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(AuthCode)
        .where(
            AuthCode.user_id == user.id,
            AuthCode.purpose == purpose,
            AuthCode.consumed_at.is_(None),
        )
        .order_by(AuthCode.created_at.desc())
        .limit(1)
    )
    auth_code = result.scalar_one_or_none()
    if not auth_code:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No active verification code found")

    if auth_code.expires_at <= now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification code expired")

    if auth_code.attempts >= MAX_OTP_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed attempts. Please request a new code.",
        )

    expected_hash = hash_otp(code.strip(), purpose)
    if auth_code.code_hash != expected_hash:
        auth_code.attempts += 1
        await db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification code")

    auth_code.consumed_at = now


@router.post("/signup", status_code=status.HTTP_201_CREATED)
async def signup(payload: SignupRequest, db: AsyncSession = Depends(get_db)) -> dict:
    email = payload.email.lower().strip()
    existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing:
        if existing.is_verified:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
        existing.display_name = payload.display_name.strip()
        existing.password_hash = hash_password(payload.password)
        await db.commit()
        await _issue_otp(db, existing, "email_verify")
        return {"message": "Verification code sent to email", "email": existing.email}

    user = User(
        email=email,
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        is_verified=False,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    await _issue_otp(db, user, "email_verify")
    return {"message": "Verification code sent to email", "email": user.email}


@router.post("/verify-otp", response_model=UserOut)
async def verify_otp(
    payload: VerifyOtpRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> User:
    email = payload.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    await _verify_otp_code(db, user, "email_verify", payload.code)
    user.is_verified = True
    await db.commit()
    await db.refresh(user)

    _set_session_cookie(response, user.id)
    return user


@router.post("/resend-otp")
async def resend_otp(payload: EmailOnlyRequest, db: AsyncSession = Depends(get_db)) -> dict:
    email = payload.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user:
        return {"message": "If an unverified account exists, a code has been sent."}
    if user.is_verified:
        return {"message": "Account is already verified."}

    await _issue_otp(db, user, "email_verify")
    return {"message": "Verification code sent."}


@router.post("/login", response_model=UserOut)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> User:
    email = payload.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not user.is_verified:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Email not verified")

    _set_session_cookie(response, user.id)
    return user


@router.post("/logout")
async def logout(response: Response) -> dict:
    settings = get_settings()
    response.delete_cookie(key=settings.cookie_name, path="/")
    return {"message": "Logged out"}


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.post("/forgot-password")
async def forgot_password(payload: EmailOnlyRequest, db: AsyncSession = Depends(get_db)) -> dict:
    email = payload.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user and user.is_verified:
        await _issue_otp(db, user, "password_reset")
    return {"message": "If an account exists for that email, a reset code has been sent."}


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)) -> dict:
    email = payload.email.lower().strip()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid reset request")

    await _verify_otp_code(db, user, "password_reset", payload.code)
    user.password_hash = hash_password(payload.new_password)
    await db.commit()
    return {"message": "Password has been reset. You can now sign in."}

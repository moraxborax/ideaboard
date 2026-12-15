import secrets
from urllib.parse import urlencode
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.security import create_access_token, generate_oauth_state
from app.config import Settings, get_settings
from app.database import get_db
from app.models import User

router = APIRouter(prefix="/api/auth", tags=["auth"])

GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"
GITHUB_EMAILS_URL = "https://api.github.com/user/emails"


class UserOut(BaseModel):
    id: UUID
    github_login: str
    display_name: str
    email: str | None
    avatar_url: str | None

    model_config = {"from_attributes": True}


def _redirect_uri(settings: Settings) -> str:
    if settings.github_redirect_uri:
        return settings.github_redirect_uri.strip()
    return f"{settings.frontend_origin.rstrip('/')}/api/auth/github/callback"


def _set_session_cookie(response: Response, user_id: UUID, settings: Settings) -> None:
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


def _login_error_redirect(settings: Settings, code: str) -> RedirectResponse:
    target = f"{settings.frontend_origin.rstrip('/')}/login?error={code}"
    resp = RedirectResponse(url=target, status_code=status.HTTP_302_FOUND)
    resp.delete_cookie(key=settings.oauth_state_cookie_name, path="/")
    return resp


async def _exchange_github_code(
    code: str, redirect_uri: str, settings: Settings
) -> tuple[dict, str | None]:
    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            GITHUB_TOKEN_URL,
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret,
                "code": code,
                "redirect_uri": redirect_uri,
            },
        )
        token_resp.raise_for_status()
        access_token = token_resp.json().get("access_token")
        if not access_token:
            raise ValueError("Missing access_token from GitHub")

        api_headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/vnd.github+json",
        }
        user_resp = await client.get(GITHUB_USER_URL, headers=api_headers)
        user_resp.raise_for_status()
        profile = user_resp.json()

        email = profile.get("email")
        if not email:
            emails_resp = await client.get(GITHUB_EMAILS_URL, headers=api_headers)
            if emails_resp.is_success:
                emails = emails_resp.json()
                primary_verified = next(
                    (e["email"] for e in emails if e.get("primary") and e.get("verified")),
                    None,
                )
                any_verified = next(
                    (e["email"] for e in emails if e.get("verified")),
                    None,
                )
                email = primary_verified or any_verified

        return profile, email


@router.get("/github/login")
async def github_login() -> RedirectResponse:
    settings = get_settings()
    if not settings.github_client_id or not settings.github_client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GitHub OAuth is not configured on the server",
        )

    state = generate_oauth_state()
    params = urlencode(
        {
            "client_id": settings.github_client_id,
            "redirect_uri": _redirect_uri(settings),
            "scope": "read:user user:email",
            "state": state,
        }
    )
    resp = RedirectResponse(url=f"{GITHUB_AUTHORIZE_URL}?{params}", status_code=status.HTTP_302_FOUND)
    resp.set_cookie(
        key=settings.oauth_state_cookie_name,
        value=state,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=600,
        path="/",
    )
    return resp


@router.get("/github/callback")
async def github_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    settings = get_settings()
    if error:
        return _login_error_redirect(settings, "github_denied")

    cookie_state = request.cookies.get(settings.oauth_state_cookie_name)
    if not code or not state or not cookie_state or not secrets.compare_digest(state, cookie_state):
        return _login_error_redirect(settings, "invalid_state")

    if not settings.github_client_id or not settings.github_client_secret:
        return _login_error_redirect(settings, "oauth_unconfigured")

    try:
        profile, email = await _exchange_github_code(code, _redirect_uri(settings), settings)
    except Exception:
        return _login_error_redirect(settings, "github_exchange_failed")

    github_id = int(profile["id"])
    github_login_name = str(profile["login"])
    display_name = str(profile.get("name") or github_login_name)[:120]
    avatar_url = profile.get("avatar_url")
    normalized_email = email.lower().strip() if isinstance(email, str) and email.strip() else None

    user = (await db.execute(select(User).where(User.github_id == github_id))).scalar_one_or_none()
    if user is None:
        user = User(
            github_id=github_id,
            github_login=github_login_name,
            display_name=display_name,
            email=normalized_email,
            avatar_url=avatar_url,
        )
        db.add(user)
    else:
        user.github_login = github_login_name
        user.display_name = display_name
        user.avatar_url = avatar_url
        if normalized_email:
            user.email = normalized_email

    await db.commit()
    await db.refresh(user)

    board_url = f"{settings.frontend_origin.rstrip('/')}/board"
    resp = RedirectResponse(url=board_url, status_code=status.HTTP_302_FOUND)
    resp.delete_cookie(key=settings.oauth_state_cookie_name, path="/")
    _set_session_cookie(resp, user.id, settings)
    return resp


@router.post("/logout")
async def logout(response: Response) -> dict:
    settings = get_settings()
    response.delete_cookie(key=settings.cookie_name, path="/")
    return {"message": "Logged out"}


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user

import math
import os
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import httpx
import pytest

os.environ["IDEABOARD_SKIP_MODEL_LOAD"] = "1"

from app.auth import router as auth_router_mod  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services.embeddings import embedding_service  # noqa: E402


@pytest.mark.asyncio
async def test_github_oauth_lifecycle_and_goldilocks_board(monkeypatch):
    def _vec(angle_deg: float) -> list[float]:
        v = [0.0] * 1024
        v[0] = math.cos(math.radians(angle_deg))
        v[1] = math.sin(math.radians(angle_deg))
        return v

    async def fake_embed_thought(title: str, _description: str) -> list[float]:
        if "Alpha" in title:
            return _vec(0.0)
        if "Beta" in title:
            return _vec(52.0)  # cos(52) ~= 0.6157 (Goldilocks!)
        return _vec(120.0)

    monkeypatch.setattr(embedding_service, "embed_thought", fake_embed_thought)

    settings = get_settings()
    monkeypatch.setattr(settings, "github_client_id", "test-client-id")
    monkeypatch.setattr(settings, "github_client_secret", "test-client-secret")

    suffix = uuid4().hex[:8]
    gh_id_a = 900_000_000 + int.from_bytes(os.urandom(3), "big")
    gh_id_b = gh_id_a + 1

    async def fake_exchange(code: str, _redirect_uri: str, _settings):
        if code == "code-alice":
            return (
                {
                    "id": gh_id_a,
                    "login": f"alice-{suffix}",
                    "name": "Alice",
                    "avatar_url": "https://avatars.githubusercontent.com/u/1?v=4",
                    "email": None,
                },
                f"alice-{suffix}@example.com",
            )
        if code == "code-bob":
            return (
                {
                    "id": gh_id_b,
                    "login": f"bob-{suffix}",
                    "name": "Bob",
                    "avatar_url": "https://avatars.githubusercontent.com/u/2?v=4",
                    "email": f"bob-{suffix}@example.com",
                },
                f"bob-{suffix}@example.com",
            )
        raise ValueError("Unknown test code")

    monkeypatch.setattr(auth_router_mod, "_exchange_github_code", fake_exchange)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client_a, \
            httpx.AsyncClient(transport=transport, base_url="http://test") as client_b:

        # 1. Start GitHub login -> 302 to github.com + state cookie
        r_login = await client_a.get("/api/auth/github/login", follow_redirects=False)
        assert r_login.status_code == 302
        location = r_login.headers["location"]
        assert location.startswith("https://github.com/login/oauth/authorize?")
        state_a = parse_qs(urlparse(location).query)["state"][0]

        # 2. Invalid state -> redirects back to /login?error=invalid_state and clears state cookie
        r_bad = await client_a.get(
            "/api/auth/github/callback?code=code-alice&state=wrong-state",
            follow_redirects=False,
        )
        assert r_bad.status_code == 302
        assert "error=invalid_state" in r_bad.headers["location"]

        # 3. Fresh login + valid callback for Alice -> sets session cookie & redirects to /board
        r_login_a2 = await client_a.get("/api/auth/github/login", follow_redirects=False)
        state_a = parse_qs(urlparse(r_login_a2.headers["location"]).query)["state"][0]
        r_cb_a = await client_a.get(
            f"/api/auth/github/callback?code=code-alice&state={state_a}",
            follow_redirects=False,
        )
        assert r_cb_a.status_code == 302
        assert r_cb_a.headers["location"].endswith("/board")

        r_me = await client_a.get("/api/auth/me")
        assert r_me.status_code == 200
        assert r_me.json()["github_login"] == f"alice-{suffix}"
        assert r_me.json()["email"] == f"alice-{suffix}@example.com"

        # 4. Login Bob via GitHub OAuth
        r_login_b = await client_b.get("/api/auth/github/login", follow_redirects=False)
        state_b = parse_qs(urlparse(r_login_b.headers["location"]).query)["state"][0]
        r_cb_b = await client_b.get(
            f"/api/auth/github/callback?code=code-bob&state={state_b}",
            follow_redirects=False,
        )
        assert r_cb_b.status_code == 302

        # 5. Both users post Goldilocks-related thoughts
        r1 = await client_a.post(
            "/api/thoughts",
            json={"title": "Alpha distributed cache", "description": "Exploring CRDTs for offline notes"},
        )
        assert r1.status_code == 201
        t1_id = r1.json()["id"]

        r2 = await client_b.post(
            "/api/thoughts",
            json={"title": "Beta conflict resolution", "description": "Building local-first sync engines"},
        )
        assert r2.status_code == 201
        t2_id = r2.json()["id"]

        board = (await client_a.get("/api/board")).json()
        t1 = next(t for t in board["thoughts"] if t["id"] == t1_id)
        t2 = next(t for t in board["thoughts"] if t["id"] == t2_id)
        assert t1["constellation_id"] is not None
        assert t1["constellation_id"] == t2["constellation_id"]

        # 6. Logout clears session
        assert (await client_a.post("/api/auth/logout")).status_code == 200
        assert (await client_a.get("/api/auth/me")).status_code == 401

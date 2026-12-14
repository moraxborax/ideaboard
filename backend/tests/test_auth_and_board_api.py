import os
import re
from uuid import uuid4

import httpx
import pytest

os.environ["IDEABOARD_SKIP_MODEL_LOAD"] = "1"

from app.main import app  # noqa: E402
from app.services.embeddings import embedding_service  # noqa: E402


async def _fetch_latest_otp_from_mailpit(email: str) -> str:
    async with httpx.AsyncClient() as client:
        res = await client.get("http://localhost:8025/api/v1/messages")
        res.raise_for_status()
        messages = res.json().get("messages", [])
        for msg in messages:
            to_addrs = [r.get("Address", "").lower() for r in msg.get("To", [])]
            if email.lower() in to_addrs:
                detail = await client.get(f"http://localhost:8025/api/v1/message/{msg['ID']}")
                detail.raise_for_status()
                text = detail.json().get("Text", "")
                match = re.search(r"\b(\d{6})\b", text)
                if match:
                    return match.group(1)
    raise AssertionError(f"No OTP found in Mailpit for {email}")


@pytest.mark.asyncio
async def test_auth_lifecycle_and_goldilocks_board(monkeypatch):
    # Deterministic 1024-dim unit vectors so we test real pgvector + clustering without loading 8GB weights
    def _vec(angle_deg: float) -> list[float]:
        import math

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

    suffix = uuid4().hex[:8]
    email_a = f"alice-{suffix}@example.com"
    email_b = f"bob-{suffix}@example.com"
    pw1 = "SuperSecret123!"
    pw2 = "NewerSecret456!"

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client_a, \
            httpx.AsyncClient(transport=transport, base_url="http://test") as client_b:

        # 1. Signup -> OTP verify -> /me
        r = await client_a.post(
            "/api/auth/signup",
            json={"email": email_a, "display_name": "Alice", "password": pw1},
        )
        assert r.status_code == 201
        otp_a = await _fetch_latest_otp_from_mailpit(email_a)

        r = await client_a.post("/api/auth/verify-otp", json={"email": email_a, "code": otp_a})
        assert r.status_code == 200
        assert r.json()["is_verified"] is True

        r = await client_a.get("/api/auth/me")
        assert r.status_code == 200
        assert r.json()["email"] == email_a

        # 2. Forgot password -> Reset password -> Login with new password
        r = await client_a.post("/api/auth/forgot-password", json={"email": email_a})
        assert r.status_code == 200
        reset_otp = await _fetch_latest_otp_from_mailpit(email_a)

        r = await client_a.post(
            "/api/auth/reset-password",
            json={"email": email_a, "code": reset_otp, "new_password": pw2},
        )
        assert r.status_code == 200

        r = await client_a.post("/api/auth/login", json={"email": email_a, "password": pw2})
        assert r.status_code == 200

        # 3. Second user signs up and verifies
        r = await client_b.post(
            "/api/auth/signup",
            json={"email": email_b, "display_name": "Bob", "password": pw1},
        )
        assert r.status_code == 201
        otp_b = await _fetch_latest_otp_from_mailpit(email_b)
        r = await client_b.post("/api/auth/verify-otp", json={"email": email_b, "code": otp_b})
        assert r.status_code == 200

        # 4. Both users post Goldilocks-related thoughts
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

        # 5. Cleanup created thoughts so DB returns to clean state
        assert (await client_a.delete(f"/api/thoughts/{t1_id}")).status_code == 204
        assert (await client_b.delete(f"/api/thoughts/{t2_id}")).status_code == 204

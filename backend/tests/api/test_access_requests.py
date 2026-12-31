import json
import urllib.error
import urllib.request
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

from modelbench.auth import service
from modelbench.config import Environment, Settings
from modelbench.database.connection import Database
from modelbench.database.models import User
from modelbench.main import create_app

PASSWORD = "a-strong-password"
ORIGIN = {"Origin": "http://test"}


def local_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "environment": Environment.PRODUCTION,
        "database_url": "postgresql+asyncpg://localhost:5432/modelbench",
        "log_level": "CRITICAL",
        "api_auth_token": "s" * 48,
        "auth_mode": "local",
        "rate_limit_per_minute": 0,
        "cors_origins": ["http://test"],
        "cookie_secure": False,
    }
    values.update(overrides)
    return Settings(**values)


def build_app(database: Database, **overrides: object) -> FastAPI:
    return create_app(local_settings(**overrides), database=database)


@pytest.fixture
async def access_client(database: Database) -> AsyncIterator[httpx.AsyncClient]:
    app = build_app(database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def admin_client(access_client: httpx.AsyncClient) -> httpx.AsyncClient:
    setup = await access_client.post(
        "/api/v1/auth/setup",
        json={"email": "admin@example.com", "name": "Admin", "password": PASSWORD},
    )
    assert setup.status_code == 201
    return access_client


def request_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Aisha Khan",
        "email": "Aisha@Acme-QA.example",
        "company": "Acme QA Studio",
        "role_requested": "qa_engineer",
        "phone": "+44 20 7946 0958",
        "message": "We need to evaluate release candidates.",
        "website": "",
    }
    payload.update(overrides)
    return payload


async def _submit(client: httpx.AsyncClient, **overrides: object) -> httpx.Response:
    return await client.post(
        "/api/v1/access-requests/submit",
        json=request_payload(**overrides),
    )


class _FakeResponse:
    status = 200

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False


async def test_public_submit_stores_pending_request_without_creating_user(
    access_client: httpx.AsyncClient, database: Database
) -> None:
    response = await _submit(access_client)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["ok"] is True
    assert body["id"]
    assert "review" in body["message"].lower()

    from modelbench.database.models import AccessRequest

    async with database.session() as session:
        row = await session.scalar(select(AccessRequest))
        assert row is not None
        assert row.email == "aisha@acme-qa.example"
        assert row.name == "Aisha Khan"
        assert row.company == "Acme QA Studio"
        assert row.role_requested == "qa_engineer"
        assert row.phone == "+44 20 7946 0958"
        assert row.message == "We need to evaluate release candidates."
        assert row.status == "pending"
        assert row.provisioned_user_id is None
        assert row.reviewed_at is None
        users = (await session.scalars(select(User))).all()
        assert users == []


async def test_public_submit_posts_request_to_slack_webhook(
    monkeypatch: pytest.MonkeyPatch, database: Database
) -> None:
    webhook = "https://hooks.slack.test/services/same-channel"
    monkeypatch.setenv("MODELBENCH_SLACK_ACCESS_REQUEST_WEBHOOK_URL", webhook)
    captured: dict[str, object] = {}

    def fake_urlopen(req: urllib.request.Request, timeout: int = 0) -> _FakeResponse:
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["timeout"] = timeout
        captured["payload"] = json.loads(req.data.decode("utf-8"))
        return _FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    app = build_app(database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await _submit(client, role_requested="security_reviewer")

    assert response.status_code == 201, response.text
    assert captured["url"] == webhook
    assert captured["method"] == "POST"
    assert captured["timeout"] == 5
    payload = captured["payload"]
    assert isinstance(payload, dict)
    text = str(payload["text"])
    assert "New ModelBench AI access request" in text
    assert "Aisha Khan" in text
    assert "aisha@acme-qa.example" in text
    assert "Acme QA Studio" in text
    assert "security_reviewer" in text
    assert "+44 20 7946 0958" in text
    assert "We need to evaluate release candidates." in text
    assert "http://test/access-requests" in text
    assert str(response.json()["id"]) in text


async def test_public_submit_continues_when_slack_delivery_fails(
    monkeypatch: pytest.MonkeyPatch, database: Database
) -> None:
    monkeypatch.setenv(
        "MODELBENCH_SLACK_ACCESS_REQUEST_WEBHOOK_URL",
        "https://hooks.slack.test/services/same-channel",
    )

    def failing_urlopen(req: urllib.request.Request, timeout: int = 0) -> _FakeResponse:
        raise urllib.error.URLError("network down")

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)
    app = build_app(database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await _submit(client)

    assert response.status_code == 201, response.text
    from modelbench.database.models import AccessRequest

    async with database.session() as session:
        assert await session.scalar(select(AccessRequest)) is not None


async def test_submit_validates_required_fields_honeypot_and_role(
    access_client: httpx.AsyncClient, database: Database
) -> None:
    from modelbench.database.models import AccessRequest

    for field in ("name", "email", "company", "role_requested", "phone", "message"):
        payload = request_payload()
        payload.pop(field)
        response = await access_client.post("/api/v1/access-requests/submit", json=payload)
        assert response.status_code == 422, (field, response.text)

    blank = await _submit(access_client, phone="   ")
    assert blank.status_code == 422

    invalid_email = await _submit(access_client, email="not-an-email")
    assert invalid_email.status_code == 422

    invalid_role = await _submit(access_client, role_requested="owner")
    assert invalid_role.status_code == 422

    honeypot = await _submit(access_client, website="http://spam.example")
    assert honeypot.status_code == 400
    assert honeypot.json()["error"]["code"] == "invalid_submission"

    async with database.session() as session:
        assert await session.scalar(select(AccessRequest)) is None


async def test_approve_requires_admin_and_provisions_requested_role(
    admin_client: httpx.AsyncClient, database: Database
) -> None:
    submitted = await _submit(admin_client, role_requested="security_reviewer")
    assert submitted.status_code == 201
    request_id = submitted.json()["id"]

    viewer = await admin_client.post(
        "/api/v1/users",
        json={
            "email": "viewer@example.com",
            "name": "Viewer",
            "role": "viewer",
            "password": PASSWORD,
        },
        headers=ORIGIN,
    )
    assert viewer.status_code == 201
    app = admin_client._transport.app  # type: ignore[attr-defined]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as viewer_client:
        assert (
            await viewer_client.post(
                "/api/v1/auth/login",
                json={"email": "viewer@example.com", "password": PASSWORD},
            )
        ).status_code == 200
        forbidden_list = await viewer_client.get("/api/v1/access-requests")
        assert forbidden_list.status_code == 403
        assert forbidden_list.json()["error"]["code"] == "permission_denied"
        forbidden_approve = await viewer_client.post(
            f"/api/v1/access-requests/{request_id}/approve",
            json={},
            headers=ORIGIN,
        )
        assert forbidden_approve.status_code == 403

    approved = await admin_client.post(
        f"/api/v1/access-requests/{request_id}/approve",
        json={"admin_notes": "Approved for security testing"},
        headers=ORIGIN,
    )
    assert approved.status_code == 201, approved.text
    body = approved.json()
    assert body["ok"] is True
    assert body["email_sent"] is False
    assert body["request"]["status"] == "approved"
    assert body["request"]["is_provisioned"] is True
    assert body["request"]["reviewed_by_name"] == "Admin"
    assert body["request"]["admin_notes"] == "Approved for security testing"
    account = body["account"]
    assert account["email"] == "aisha@acme-qa.example"
    assert account["name"] == "Aisha Khan"
    assert account["role"] == "security_reviewer"
    assert "/setup-password?token=" in account["password_reset_url"]
    assert "email" not in account or "password" not in account

    async with database.session() as session:
        user = await session.scalar(select(User).where(User.email == "aisha@acme-qa.example"))
        assert user is not None
        assert user.role == "security_reviewer"
        assert user.is_active is True

    before_login = await admin_client.post(
        "/api/v1/auth/login",
        json={"email": "aisha@acme-qa.example", "password": PASSWORD},
    )
    assert before_login.status_code == 401

    again = await admin_client.post(
        f"/api/v1/access-requests/{request_id}/approve",
        json={},
        headers=ORIGIN,
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "already_provisioned"


async def test_password_setup_link_is_single_use_and_expires(
    admin_client: httpx.AsyncClient, database: Database
) -> None:
    submitted = await _submit(admin_client, role_requested="qa_engineer")
    request_id = submitted.json()["id"]
    approved = await admin_client.post(
        f"/api/v1/access-requests/{request_id}/approve",
        json={},
        headers=ORIGIN,
    )
    assert approved.status_code == 201, approved.text
    setup_url = approved.json()["account"]["password_reset_url"]
    token = setup_url.split("token=", 1)[1]

    too_short = await admin_client.post(
        "/api/v1/auth/password-setup",
        json={"token": token, "new_password": "short"},
    )
    assert too_short.status_code == 422
    assert too_short.json()["error"]["code"] == "password_policy"

    invalid = await admin_client.post(
        "/api/v1/auth/password-setup",
        json={"token": "wrong-token", "new_password": "New-Strong-Password-2026!"},
    )
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "invalid_setup_token"

    completed = await admin_client.post(
        "/api/v1/auth/password-setup",
        json={"token": token, "new_password": "New-Strong-Password-2026!"},
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["ok"] is True
    assert completed.json()["email"] == "aisha@acme-qa.example"

    reused = await admin_client.post(
        "/api/v1/auth/password-setup",
        json={"token": token, "new_password": "Another-Strong-Password-2026!"},
    )
    assert reused.status_code == 400
    assert reused.json()["error"]["code"] == "invalid_setup_token"

    app = admin_client._transport.app  # type: ignore[attr-defined]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as requester_client:
        login = await requester_client.post(
            "/api/v1/auth/login",
            json={
                "email": "aisha@acme-qa.example",
                "password": "New-Strong-Password-2026!",
            },
        )
    assert login.status_code == 200, login.text
    assert login.json()["role"] == "qa_engineer"

    # A fresh link from the admin console must expire after 24 hours.
    reset_request = await admin_client.post(
        f"/api/v1/access-requests/{request_id}/password-reset-link",
        json={},
        headers=ORIGIN,
    )
    assert reset_request.status_code == 200, reset_request.text
    fresh_token = reset_request.json()["password_reset_url"].split("token=", 1)[1]
    from modelbench.database.models import PasswordResetToken

    async with database.session() as session:
        row = await session.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == service.hash_session_token(fresh_token)
            )
        )
        assert row is not None
        row.expires_at = datetime.now(UTC) - timedelta(minutes=1)

    expired = await admin_client.post(
        "/api/v1/auth/password-setup",
        json={"token": fresh_token, "new_password": "Expired-Strong-Password-2026!"},
    )
    assert expired.status_code == 400
    assert expired.json()["error"]["code"] == "invalid_setup_token"


async def test_reject_and_notes_review_flow(
    admin_client: httpx.AsyncClient, database: Database
) -> None:
    first = await _submit(admin_client, email="first@example.com")
    second = await _submit(admin_client, email="second@example.com")
    first_id = first.json()["id"]
    second_id = second.json()["id"]

    rejected = await admin_client.patch(
        f"/api/v1/access-requests/{first_id}",
        json={"status": "rejected", "admin_notes": "Not a fit for now."},
        headers=ORIGIN,
    )
    assert rejected.status_code == 200, rejected.text
    body = rejected.json()
    assert body["status"] == "rejected"
    assert body["admin_notes"] == "Not a fit for now."
    assert body["reviewed_by_name"] == "Admin"
    assert body["reviewed_at"] is not None

    listing = await admin_client.get("/api/v1/access-requests?status=rejected")
    assert listing.status_code == 200
    rows = listing.json()
    assert [row["id"] for row in rows] == [first_id]

    all_rows = await admin_client.get("/api/v1/access-requests")
    assert {row["id"] for row in all_rows.json()} == {first_id, second_id}

    cannot_patch_approve = await admin_client.patch(
        f"/api/v1/access-requests/{second_id}",
        json={"status": "approved"},
        headers=ORIGIN,
    )
    assert cannot_patch_approve.status_code == 422

    approved = await admin_client.post(
        f"/api/v1/access-requests/{second_id}/approve",
        json={},
        headers=ORIGIN,
    )
    assert approved.status_code == 201
    provisioned = await admin_client.patch(
        f"/api/v1/access-requests/{second_id}",
        json={"status": "rejected"},
        headers=ORIGIN,
    )
    assert provisioned.status_code == 409
    assert provisioned.json()["error"]["code"] == "already_provisioned"

    not_provisioned = await admin_client.post(
        f"/api/v1/access-requests/{first_id}/password-reset-link",
        json={},
        headers=ORIGIN,
    )
    assert not_provisioned.status_code == 400
    assert not_provisioned.json()["error"]["code"] == "not_provisioned"


async def test_approve_conflicts_when_email_already_exists(
    admin_client: httpx.AsyncClient, database: Database
) -> None:
    async with database.session() as session:
        await service.create_user(
            session,
            email="existing@example.com",
            name="Existing",
            role="viewer",
            password=PASSWORD,
        )
    submitted = await _submit(admin_client, email="existing@example.com")
    request_id = submitted.json()["id"]

    response = await admin_client.post(
        f"/api/v1/access-requests/{request_id}/approve",
        json={},
        headers=ORIGIN,
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "user_exists"

    listing = await admin_client.get("/api/v1/access-requests")
    row = next(item for item in listing.json() if item["id"] == request_id)
    assert row["status"] == "pending"
    assert row["is_provisioned"] is False


async def test_approval_sends_setup_email_with_resend_when_configured(
    monkeypatch: pytest.MonkeyPatch, database: Database
) -> None:
    monkeypatch.setenv("MODELBENCH_RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv(
        "MODELBENCH_ACCESS_REQUEST_FROM_EMAIL", "ModelBench AI <noreply@olivecv.com>"
    )
    captured: dict[str, object] = {}

    def fake_urlopen(req: urllib.request.Request, timeout: int = 0) -> _FakeResponse:
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["user_agent"] = req.get_header("User-agent")
        captured["accept"] = req.get_header("Accept")
        captured["timeout"] = timeout
        captured["payload"] = json.loads(req.data.decode("utf-8"))
        return _FakeResponse()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    app = build_app(database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/auth/setup",
            json={"email": "admin@example.com", "name": "Admin", "password": PASSWORD},
        )
        submitted = await _submit(client)
        request_id = submitted.json()["id"]
        approved = await client.post(
            f"/api/v1/access-requests/{request_id}/approve",
            json={},
            headers=ORIGIN,
        )

    assert approved.status_code == 201, approved.text
    body = approved.json()
    assert body["email_sent"] is True
    assert body["account"]["password_reset_url"] in str(
        captured["payload"]  # type: ignore[arg-type]
    )
    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["auth"] == "Bearer re_test_key"
    assert captured["user_agent"] == "ModelBenchAI/1.0 (ResendEmailClient)"
    assert captured["accept"] == "application/json"
    assert captured["timeout"] == 10
    payload = captured["payload"]
    assert isinstance(payload, dict)
    assert payload["from"] == "ModelBench AI <noreply@olivecv.com>"
    assert payload["to"] == ["aisha@acme-qa.example"]
    assert payload["subject"] == "Your ModelBench AI account is ready"
    assert body["account"]["password_reset_url"] in payload["text"]
    assert "QA Engineer" in payload["text"]
    assert "expires in 24 hours" in payload["text"]


async def test_approval_falls_back_to_copyable_link_when_email_fails(
    monkeypatch: pytest.MonkeyPatch, database: Database
) -> None:
    monkeypatch.setenv("MODELBENCH_RESEND_API_KEY", "re_test_key")

    def failing_urlopen(req: urllib.request.Request, timeout: int = 0) -> _FakeResponse:
        raise urllib.error.URLError("delivery failed")

    monkeypatch.setattr(urllib.request, "urlopen", failing_urlopen)
    app = build_app(database)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/auth/setup",
            json={"email": "admin@example.com", "name": "Admin", "password": PASSWORD},
        )
        submitted = await _submit(client)
        request_id = submitted.json()["id"]
        approved = await client.post(
            f"/api/v1/access-requests/{request_id}/approve",
            json={},
            headers=ORIGIN,
        )

    assert approved.status_code == 201, approved.text
    body = approved.json()
    assert body["email_sent"] is False
    assert "/setup-password?token=" in body["account"]["password_reset_url"]
    assert "could not be sent" in body["message"].lower()
    assert "copy" in body["message"].lower()

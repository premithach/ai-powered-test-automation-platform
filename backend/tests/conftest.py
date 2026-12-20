from collections.abc import Iterator
import json

import pytest
from fastapi.testclient import TestClient

from app import main
from app.database import get_engine
from app.models import Base


def sample_generated_cases() -> list[dict]:
    return [
        {"title": f"Check {category.lower()} flow", "description": f"Verify the {category.lower()} scenario for account recovery.",
         "preconditions": "A registered customer account exists.", "steps": ["Open account recovery", "Submit the scenario"],
         "expected_result": "The application shows the expected outcome.", "category": category, "priority": priority}
        for category, priority in [("Positive", "High"), ("Negative", "High"), ("Boundary", "Medium"), ("Edge case", "Low")]
    ]


def sample_playwright_script() -> str:
    return """import { test, expect } from '@playwright/test';

test('customer can recover an account', async ({ page }) => {
  await page.goto('/account/recovery');
  await page.getByRole('button', { name: 'Send recovery link' }).click();
  await expect(page.getByRole('status')).toHaveText('Check your email for a recovery link');
});
"""


def install_openai_response(monkeypatch, output: dict | str, status: str = "completed") -> dict:
    """Replace the backend's OpenAI HTTP call with a deterministic Responses API reply."""
    select_openai(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-backend-key")
    observed: dict = {}
    raw_text = output if isinstance(output, str) else json.dumps(output)

    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self):
            return json.dumps({"status": status, "output": [{"type": "message", "content": [{"type": "output_text", "text": raw_text}]}]}).encode()

    def fake_urlopen(request, timeout):
        observed["url"] = request.full_url
        observed["timeout"] = timeout
        observed["headers"] = dict(request.header_items())
        observed["payload"] = json.loads(request.data)
        return FakeResponse()

    monkeypatch.setattr(main.urllib.request, "urlopen", fake_urlopen)
    return observed


def install_openai_script_response(monkeypatch, code: str | None = None, raw_output: str | None = None, status: str = "completed") -> dict:
    return install_openai_response(
        monkeypatch,
        raw_output if raw_output is not None else {"code": code or sample_playwright_script()},
        status=status,
    )


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    """Run each test against a fresh SQLite file under pytest's temp directory."""
    original_path = main.DB_PATH
    test_database = tmp_path / "test-workspace.sqlite3"
    main.configure_database(test_database)
    Base.metadata.create_all(get_engine())
    try:
        with TestClient(main.app) as test_client:
            assert main.DB_PATH == test_database
            yield test_client
    finally:
        main.configure_database(original_path)


def register(client: TestClient, email: str, name: str = "Test User") -> tuple[dict, dict[str, str]]:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "safe-password-123"},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    return payload, {"Authorization": f"Bearer {payload['token']}"}


def create_project(client: TestClient, headers: dict[str, str], name: str = "Test project") -> dict:
    response = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"name": name, "description": "Project created by an API test"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_requirement(client: TestClient, headers: dict[str, str], project_id: str) -> dict:
    response = client.post(
        f"/api/v1/projects/{project_id}/requirements",
        headers=headers,
        json={
            "title": "Customer password reset",
            "description": "A customer can reset a forgotten account password.",
            "acceptance_criteria": "A valid reset link updates the password.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def create_test_case(client: TestClient, headers: dict[str, str], requirement_id: str) -> dict:
    response = client.post(
        f"/api/v1/requirements/{requirement_id}/test-cases",
        headers=headers,
        json={
            "title": "Reject an expired reset link",
            "description": "Check that an expired reset link cannot change a password.",
            "category": "Negative",
            "priority": "High",
            "preconditions": "A reset link has expired.",
            "steps": ["Open the expired link", "Submit a new password"],
            "expected_result": "The password remains unchanged and an error is shown.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def select_openai(monkeypatch):
    import os
    from app import providers
    monkeypatch.setattr(providers, "DEFAULT", "openai")
    monkeypatch.setattr(providers, "server_key", lambda user, provider: os.getenv("OPENAI_API_KEY", ""))


@pytest.fixture(autouse=True)
def isolated_ai_environment(monkeypatch, tmp_path):
    from app import providers
    monkeypatch.setattr(providers, "KEY_PATH", tmp_path / ".ai-key")
    for key in ("AI_ENV_USER_ID", "AI_SETTINGS_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(key, raising=False)

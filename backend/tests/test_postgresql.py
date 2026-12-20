"""Opt-in integration coverage. Set TEST_POSTGRESQL_URL to a disposable test DB."""
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient
from app import main
from conftest import create_project, create_requirement, create_test_case, install_openai_script_response, register


@pytest.fixture
def postgres_client():
    url = os.getenv("TEST_POSTGRESQL_URL")
    if not url:
        pytest.skip("Set TEST_POSTGRESQL_URL to run PostgreSQL integration tests")
    database_name = urlparse(url).path.lstrip("/").lower()
    if not database_name.startswith("test_"):
        pytest.fail("Refusing to modify PostgreSQL database unless its name starts with 'test_'")
    env = os.environ.copy()
    env["DATABASE_URL"] = url
    alembic = [sys.executable, "-m", "alembic", "-c", "alembic.ini"]
    backend_dir = Path(__file__).resolve().parents[1]
    subprocess.run([*alembic, "upgrade", "head"], cwd=backend_dir, env=env, check=True, capture_output=True, text=True)
    main.configure_database(url)
    try:
        with TestClient(main.app) as client:
            yield client
    finally:
        subprocess.run([*alembic, "downgrade", "base"], cwd=backend_dir, env=env, check=True, capture_output=True, text=True)
        main.configure_database()


def test_postgresql_auth_project_requirement_case_and_account_isolation(postgres_client, monkeypatch):
    client = postgres_client
    email_a = f"pg-a-{os.urandom(4).hex()}@example.test"
    _, headers_a = register(client, email_a, "User A")
    assert client.post("/api/v1/auth/login", json={
        "email": email_a, "password": "safe-password-123"
    }).status_code == 200
    email_b = f"pg-b-{os.urandom(4).hex()}@example.test"
    _, headers_b = register(client, email_b, "User B")

    project = create_project(client, headers_b, "Private PostgreSQL project")
    requirement = create_requirement(client, headers_b, project["id"])
    case = create_test_case(client, headers_b, requirement["id"])
    assert case["requirement_id"] == requirement["id"]
    assert client.patch(f"/api/v1/projects/{project['id']}", headers=headers_b, json={"description": "Updated"}).status_code == 200
    assert client.patch(f"/api/v1/requirements/{requirement['id']}", headers=headers_b, json={"status": "Ready"}).status_code == 200
    assert client.patch(f"/api/v1/test-cases/{case['id']}", headers=headers_b, json={"title": "Updated case", "status": "Approved"}).status_code == 200
    install_openai_script_response(monkeypatch)
    generated_script = client.post(f"/api/v1/test-cases/{case['id']}/generate-script", headers=headers_b)
    assert generated_script.status_code == 200
    script = generated_script.json()
    edited = client.patch(f"/api/v1/scripts/{script['id']}", headers=headers_b, json={"code": script["code"] + "\n// edited"})
    assert edited.status_code == 200
    assert edited.json()["status"] == "Draft"
    assert client.post(f"/api/v1/scripts/{script['id']}/approve", headers=headers_b).status_code == 200
    execution = client.post(f"/api/v1/scripts/{script['id']}/execute", headers=headers_b)
    assert execution.status_code == 202
    assert execution.json()["project_id"] == project["id"]

    assert project["id"] not in {p["id"] for p in client.get("/api/v1/projects", headers=headers_a).json()}
    assert client.get(f"/api/v1/projects/{project['id']}", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/projects/{project['id']}", headers=headers_a, json={"name": "Stolen"}).status_code == 404
    assert client.delete(f"/api/v1/projects/{project['id']}", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/requirements/{requirement['id']}", headers=headers_a, json={"status": "Draft"}).status_code == 404
    assert client.delete(f"/api/v1/requirements/{requirement['id']}", headers=headers_a).status_code == 404
    assert client.get(f"/api/v1/requirements/{requirement['id']}/test-cases", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/test-cases/{case['id']}", headers=headers_a, json={"status": "Approved"}).status_code == 404
    assert client.delete(f"/api/v1/test-cases/{case['id']}", headers=headers_a).status_code == 404
    assert client.patch(f"/api/v1/scripts/{script['id']}", headers=headers_a, json={"code": "// stolen"}).status_code == 404
    assert client.post(f"/api/v1/scripts/{script['id']}/execute", headers=headers_a).status_code == 404
    assert client.get(f"/api/v1/projects/{project['id']}/executions", headers=headers_a).status_code == 404
    assert client.get(f"/api/v1/projects/{project['id']}", headers=headers_b).status_code == 200

    own_project = create_project(client, headers_a, "User A disposable project")
    assert client.get(f"/api/v1/projects/{own_project['id']}", headers=headers_a).status_code == 200
    assert client.delete(f"/api/v1/projects/{own_project['id']}", headers=headers_a).status_code == 204

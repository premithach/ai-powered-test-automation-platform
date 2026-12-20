from fastapi.testclient import TestClient

from conftest import create_project, create_requirement, create_test_case, install_openai_response, install_openai_script_response, register, sample_generated_cases


def test_signup_creates_user_and_owned_workspace(client: TestClient) -> None:
    payload, headers = register(client, "one@example.test", "User One")

    assert payload["user"]["email"] == "one@example.test"
    assert payload["token"]
    assert "password" not in payload["user"]
    assert "password_hash" not in payload["user"]
    projects = client.get("/api/v1/projects", headers=headers)
    assert projects.status_code == 200
    assert len(projects.json()) == 1
    assert projects.json()[0]["owner_id"] == payload["user"]["id"]


def test_duplicate_email_registration_is_rejected(client: TestClient) -> None:
    register(client, "duplicate@example.test")

    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Another User", "email": "DUPLICATE@example.test", "password": "safe-password-456"},
    )
    assert response.status_code == 409


def test_login_accepts_correct_password(client: TestClient) -> None:
    register(client, "login@example.test")

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "LOGIN@example.test", "password": "safe-password-123"},
    )
    assert response.status_code == 200
    assert response.json()["user"]["email"] == "login@example.test"


def test_login_rejects_incorrect_password(client: TestClient) -> None:
    register(client, "wrong-password@example.test")

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "wrong-password@example.test", "password": "incorrect-password"},
    )
    assert response.status_code == 401


def test_missing_and_invalid_tokens_are_rejected(client: TestClient) -> None:
    assert client.get("/api/v1/projects").status_code == 401
    assert client.get("/api/v1/projects", headers={"Authorization": "Bearer invalid-token"}).status_code == 401


def test_logout_invalidates_the_session(client: TestClient) -> None:
    _, headers = register(client, "logout@example.test")
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    logout = client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.get("/api/v1/projects", headers=headers).status_code == 401


def test_user_can_create_project_requirement_and_upload_document(client: TestClient) -> None:
    _, headers = register(client, "workflow@example.test")
    project = create_project(client, headers)
    requirement = create_requirement(client, headers, project["id"])
    assert requirement["project_id"] == project["id"]

    upload = client.post(
        f"/api/v1/projects/{project['id']}/requirements/upload",
        headers=headers,
        files={"file": ("checkout.md", b"A customer can review the order and confirm checkout.", "text/markdown")},
    )
    assert upload.status_code == 201, upload.text
    assert upload.json()["source_filename"] == "checkout.md"
    assert "confirm checkout" in upload.json()["description"]


def test_generated_cases_require_review_before_script_draft(client: TestClient, monkeypatch) -> None:
    _, headers = register(client, "generation@example.test")
    project = create_project(client, headers)
    requirement = create_requirement(client, headers, project["id"])

    install_openai_response(monkeypatch, {"test_cases": sample_generated_cases()})
    generated = client.post(f"/api/v1/requirements/{requirement['id']}/generate-test-cases", headers=headers)
    assert generated.status_code == 200
    assert {case["category"] for case in generated.json()} == {"Positive", "Negative", "Boundary", "Edge case"}
    case_id = generated.json()[0]["id"]
    assert client.post(f"/api/v1/test-cases/{case_id}/generate-script", headers=headers).status_code == 409

    approved = client.patch(f"/api/v1/test-cases/{case_id}", headers=headers, json={"status": "Approved"})
    assert approved.status_code == 200
    install_openai_script_response(monkeypatch)
    script = client.post(f"/api/v1/test-cases/{case_id}/generate-script", headers=headers)
    assert script.status_code == 200
    assert "getByRole" in script.json()["code"]

    execution = client.post(f"/api/v1/scripts/{script.json()['id']}/execute", headers=headers)
    assert execution.status_code == 409
    approved_script = client.post(f"/api/v1/scripts/{script.json()['id']}/approve", headers=headers)
    assert approved_script.status_code == 200
    assert approved_script.json()["status"] == "Approved"
    execution = client.post(f"/api/v1/scripts/{script.json()['id']}/execute", headers=headers)
    assert execution.status_code == 202
    assert execution.json()["status"] == "blocked"


def test_script_edits_require_reapproval_and_enabled_runner_queues_only_approved_script(client: TestClient, monkeypatch) -> None:
    account, headers = register(client, "runner-queue@example.test", "Runner Queue")
    project = create_project(client, headers, "Runner project")
    requirement = create_requirement(client, headers, project["id"])
    case = create_test_case(client, headers, requirement["id"])
    client.patch(f"/api/v1/test-cases/{case['id']}", headers=headers, json={"status": "Approved"})
    install_openai_script_response(monkeypatch)
    script = client.post(f"/api/v1/test-cases/{case['id']}/generate-script", headers=headers).json()
    assert client.post(f"/api/v1/scripts/{script['id']}/execute", headers=headers).status_code == 409
    assert client.post(f"/api/v1/scripts/{script['id']}/approve", headers=headers).status_code == 200
    monkeypatch.setenv("EXECUTION_RUNNER_ENABLED", "true")
    monkeypatch.setenv("LOCAL_RUNNER_USER_ID", account["user"]["id"])
    queued = client.post(f"/api/v1/scripts/{script['id']}/execute", headers=headers)
    assert queued.status_code == 202
    assert queued.json()["status"] == "queued"

    from runner import worker
    monkeypatch.setenv("LOCAL_RUNNER_USER_ID", "different-account")
    assert worker.claim_execution() is None
    monkeypatch.setenv("LOCAL_RUNNER_USER_ID", account["user"]["id"])
    edited_code = script["code"].replace("expect(", "expect(")
    saved = client.patch(f"/api/v1/scripts/{script['id']}", headers=headers, json={"code": edited_code + "\n// reviewed edit"})
    assert saved.status_code == 200
    assert saved.json()["status"] == "Draft"
    assert client.post(f"/api/v1/scripts/{script['id']}/execute", headers=headers).status_code == 409

    client.post(f"/api/v1/scripts/{script['id']}/approve", headers=headers)
    assert worker.claim_execution() is None
    history = f"/api/v1/projects/{project['id']}/executions"
    assert client.get(history, headers=headers).json()[0]["status"] == "cancelled"
    client.post(f"/api/v1/scripts/{script['id']}/execute", headers=headers)
    monkeypatch.setattr(worker, "run_local", lambda code, progress: dict(
        status="passed", passed=1, failed=0, total=1, logs="done", error="", duration_ms=300, screenshot=None))
    assert worker.process_one()
    item = client.get(history, headers=headers).json()[0]
    assert item["status"] == "passed" and item["title"] == case["title"]


def test_execution_screenshot_is_scoped_to_project_owner(client: TestClient, monkeypatch) -> None:
    _, user_a = register(client, "run-owner@example.test", "Run Owner")
    _, user_b = register(client, "run-other@example.test", "Run Other")
    project = create_project(client, user_b, "Private run project")
    from app.main import db, now
    import uuid
    execution_id = str(uuid.uuid4())
    with db() as connection:
        connection.execute("INSERT INTO executions(id,project_id,status,passed,failed,total,summary,created_at,screenshot) VALUES(?,?,?,?,?,?,?,?,?)", (execution_id, project["id"], "failed", 0, 1, 1, "failed", now(), b"fake-png"))
    endpoint = f"/api/v1/projects/{project['id']}/executions/{execution_id}/screenshot"
    assert client.get(endpoint, headers=user_a).status_code == 404
    owner = client.get(endpoint, headers=user_b)
    assert owner.status_code == 200
    assert owner.headers["content-type"] == "image/png"
    assert owner.content == b"fake-png"


def test_users_cannot_read_update_or_delete_each_others_projects(client: TestClient) -> None:
    _, user_a = register(client, "a-project@example.test", "User A")
    _, user_b = register(client, "b-project@example.test", "User B")
    project_b = create_project(client, user_b, "User B private project")
    project_id = project_b["id"]

    own_projects = client.get("/api/v1/projects", headers=user_a)
    assert own_projects.status_code == 200
    assert project_id not in {p["id"] for p in own_projects.json()}
    assert client.get(f"/api/v1/projects/{project_id}", headers=user_a).status_code == 404
    assert client.patch(f"/api/v1/projects/{project_id}", headers=user_a, json={"name": "Hijacked"}).status_code == 404
    assert client.delete(f"/api/v1/projects/{project_id}", headers=user_a).status_code == 404
    assert client.get(f"/api/v1/projects/{project_id}", headers=user_b).json()["name"] == "User B private project"


def test_users_cannot_access_each_others_requirements_or_cases(client: TestClient) -> None:
    _, user_a = register(client, "a-requirement@example.test", "User A")
    _, user_b = register(client, "b-requirement@example.test", "User B")
    project_b = create_project(client, user_b, "B requirements")
    requirement_b = create_requirement(client, user_b, project_b["id"])
    case_b = create_test_case(client, user_b, requirement_b["id"])

    assert client.get(f"/api/v1/projects/{project_b['id']}/requirements", headers=user_a).status_code == 404
    assert client.patch(f"/api/v1/requirements/{requirement_b['id']}", headers=user_a, json={"title": "Stolen"}).status_code == 404
    assert client.delete(f"/api/v1/requirements/{requirement_b['id']}", headers=user_a).status_code == 404
    assert client.get(f"/api/v1/requirements/{requirement_b['id']}/test-cases", headers=user_a).status_code == 404
    assert client.patch(f"/api/v1/test-cases/{case_b['id']}", headers=user_a, json={"status": "Approved"}).status_code == 404
    assert client.delete(f"/api/v1/test-cases/{case_b['id']}", headers=user_a).status_code == 404
    assert client.get(f"/api/v1/requirements/{requirement_b['id']}/test-cases", headers=user_b).json()[0]["status"] == "Draft"


def test_users_cannot_access_each_others_scripts_or_execution_records(client: TestClient, monkeypatch) -> None:
    _, user_a = register(client, "a-script@example.test", "User A")
    _, user_b = register(client, "b-script@example.test", "User B")
    project_b = create_project(client, user_b, "B scripts")
    requirement_b = create_requirement(client, user_b, project_b["id"])
    case_b = create_test_case(client, user_b, requirement_b["id"])
    assert client.patch(f"/api/v1/test-cases/{case_b['id']}", headers=user_b, json={"status": "Approved"}).status_code == 200
    install_openai_script_response(monkeypatch)
    script = client.post(f"/api/v1/test-cases/{case_b['id']}/generate-script", headers=user_b)
    assert script.status_code == 200
    script_id = script.json()["id"]
    assert client.post(f"/api/v1/scripts/{script_id}/execute", headers=user_b).status_code == 409
    assert client.post(f"/api/v1/scripts/{script_id}/approve", headers=user_b).status_code == 200
    assert client.post(f"/api/v1/scripts/{script_id}/execute", headers=user_b).status_code == 202

    assert client.get(f"/api/v1/projects/{project_b['id']}/scripts", headers=user_a).status_code == 404
    assert client.patch(f"/api/v1/scripts/{script_id}", headers=user_a, json={"code": "changed"}).status_code == 404
    assert client.post(f"/api/v1/scripts/{script_id}/execute", headers=user_a).status_code == 404
    assert client.get(f"/api/v1/projects/{project_b['id']}/executions", headers=user_a).status_code == 404
    assert client.get(f"/api/v1/projects/{project_b['id']}/executions", headers=user_b).json()[0]["status"] == "blocked"


def test_delete_generated_cases(client: TestClient, monkeypatch) -> None:
    _, headers = register(client, "delete-generated@example.test")
    project = create_project(client, headers)
    requirement = create_requirement(client, headers, project["id"])
    url = f"/api/v1/requirements/{requirement['id']}"
    install_openai_response(monkeypatch, {"test_cases": sample_generated_cases()})
    cases = client.post(f"{url}/generate-test-cases", headers=headers).json()
    draft, approved = [f"/api/v1/test-cases/{case['id']}" for case in cases[:2]]
    assert client.delete(draft, headers=headers).status_code == 204
    assert client.delete(draft, headers=headers).status_code == 404
    client.patch(approved, headers=headers, json={"status": "Approved"})
    install_openai_script_response(monkeypatch)
    script = client.post(f"{approved}/generate-script", headers=headers).json()
    path = f"/api/v1/scripts/{script['id']}"
    client.post(f"{path}/approve", headers=headers)
    run = client.post(f"{path}/execute", headers=headers).json()
    assert client.delete(approved, headers=headers).status_code == 204
    remaining = client.get(f"{url}/test-cases", headers=headers).json()
    assert {c["id"] for c in remaining} == {c["id"] for c in cases[2:]}
    history = client.get(f"/api/v1/projects/{project['id']}/executions", headers=headers).json()
    assert history[0]["id"] == run["id"]
    assert history[0]["script_id"] is None
    assert history[0]["status"] == "blocked"

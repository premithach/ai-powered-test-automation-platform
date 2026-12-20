import io
import json
import urllib.error

from fastapi.testclient import TestClient

from app import main
from conftest import (
    select_openai,
    create_project,
    create_requirement,
    create_test_case,
    install_openai_script_response,
    register,
    sample_playwright_script,
)


def setup_case(client: TestClient, email: str, approved: bool = True):
    _, headers = register(client, email)
    project = create_project(client, headers, "Account recovery app")
    requirement = create_requirement(client, headers, project["id"])
    case = create_test_case(client, headers, requirement["id"])
    if approved:
        response = client.patch(f"/api/v1/test-cases/{case['id']}", headers=headers, json={"status": "Approved"})
        assert response.status_code == 200
        case = response.json()
    return headers, project, requirement, case


def test_hosted_approved_scripts_are_download_only(client, monkeypatch):
    headers, project, _, case = setup_case(client, "hosted@example.test")
    monkeypatch.setattr(main.app.state, "hosted", True, raising=False)
    path = f"/api/v1/projects/{project['id']}"
    script = client.post(f"/api/v1/test-cases/{case['id']}/scripts", headers=headers,
                         json={"code": sample_playwright_script()}).json()
    url = f"/api/v1/scripts/{script['id']}"
    assert client.post(url + "/approve", headers=headers).status_code == 200
    assert client.get(path + "/scripts", headers=headers).json()[0]["hosted"]
    assert client.get(path + "/runner", headers=headers).json()["hosted"]
    assert client.post(url + "/execute", headers=headers).status_code == 409
    assert client.get(path + "/executions", headers=headers).json() == []


def test_approved_case_generates_and_persists_ai_script_with_project_repository_context(client, monkeypatch):
    headers, project, _requirement, case = setup_case(client, "script-valid@example.test")
    repository_id = "repo-context-test"
    with main.db() as connection:
        connection.execute(
            "INSERT INTO repositories(id,project_id,full_name,default_branch,indexed_at) VALUES(?,?,?,?,?)",
            (repository_id, project["id"], "example/recovery-app", "main", main.now()),
        )
        connection.execute(
            "INSERT INTO repository_files(id,repository_id,path,content) VALUES(?,?,?,?)",
            ("file-context-test", repository_id, "src/pages/account-recovery.tsx", "export const path = '/account/recovery'; // reset link form with Send recovery link button"),
        )
    observed = install_openai_script_response(monkeypatch)

    response = client.post(f"/api/v1/test-cases/{case['id']}/generate-script", headers=headers)

    assert response.status_code == 200, response.text
    script = response.json()
    assert script["status"] == "Draft"
    assert script["test_case_id"] == case["id"]
    assert "getByRole" in script["code"]
    assert "expect(" in script["code"]
    payload = observed["payload"]
    assert payload["text"]["format"]["strict"] is True
    generation_input = json.loads(payload["input"])
    assert generation_input["approved_test_case"] == {
        "title": case["title"],
        "description": case["description"],
        "preconditions": case["preconditions"],
        "steps": case["steps"],
        "expected_result": case["expected_result"],
        "category": case["category"],
    }
    assert generation_input["indexed_repository_context"][0]["path"] == "src/pages/account-recovery.tsx"
    listed = client.get(f"/api/v1/projects/{project['id']}/scripts", headers=headers)
    assert listed.status_code == 200
    assert any(item["id"] == script["id"] for item in listed.json())


def test_unapproved_case_is_rejected_before_calling_openai(client, monkeypatch):
    headers, _project, _requirement, case = setup_case(client, "script-draft@example.test", approved=False)

    def unexpected_request(*_args, **_kwargs):
        raise AssertionError("Unapproved cases must not call OpenAI")

    monkeypatch.setattr(main.urllib.request, "urlopen", unexpected_request)
    response = client.post(f"/api/v1/test-cases/{case['id']}/generate-script", headers=headers)

    assert response.status_code == 409


def test_malformed_script_output_is_rejected_and_not_saved(client, monkeypatch):
    headers, project, _requirement, case = setup_case(client, "script-malformed@example.test")
    install_openai_script_response(monkeypatch, raw_output="not JSON")

    response = client.post(f"/api/v1/test-cases/{case['id']}/generate-script", headers=headers)

    assert response.status_code == 502
    assert client.get(f"/api/v1/projects/{project['id']}/scripts", headers=headers).json() == []


def test_invalid_playwright_code_is_rejected(client, monkeypatch):
    headers, project, _requirement, case = setup_case(client, "script-invalid-code@example.test")
    invalid = "import { test, expect } from '@playwright/test'; test('broken', async ({ page }) => { await page.waitForTimeout(4000);"
    install_openai_script_response(monkeypatch, code=invalid)

    response = client.post(f"/api/v1/test-cases/{case['id']}/generate-script", headers=headers)

    assert response.status_code == 502
    assert client.get(f"/api/v1/projects/{project['id']}/scripts", headers=headers).json() == []


def test_provider_failure_returns_error_without_saving_script(client, monkeypatch):
    headers, project, _requirement, case = setup_case(client, "script-provider-error@example.test")
    select_openai(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-backend-key")

    def provider_error(*_args, **_kwargs):
        raise urllib.error.HTTPError("https://api.openai.com/v1/responses", 500, "provider error", {}, io.BytesIO())

    monkeypatch.setattr(main.urllib.request, "urlopen", provider_error)
    response = client.post(f"/api/v1/test-cases/{case['id']}/generate-script", headers=headers)

    assert response.status_code == 502
    assert client.get(f"/api/v1/projects/{project['id']}/scripts", headers=headers).json() == []


def test_user_cannot_generate_script_from_another_users_approved_case(client, monkeypatch):
    headers_a, _project_a, _requirement_a, _case_a = setup_case(client, "script-owner-a@example.test")
    _headers_b, _project_b, _requirement_b, case_b = setup_case(client, "script-owner-b@example.test")
    select_openai(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-backend-key")

    def unexpected_request(*_args, **_kwargs):
        raise AssertionError("Unauthorized script requests must not contact OpenAI")

    monkeypatch.setattr(main.urllib.request, "urlopen", unexpected_request)
    response = client.post(f"/api/v1/test-cases/{case_b['id']}/generate-script", headers=headers_a)

    assert response.status_code == 404


def test_syntax_check_before_approval(client):
    headers, _, _, case = setup_case(client, "syntax@example.test")
    broken = sample_playwright_script() + "\nconst missing = ;"
    draft = client.post(f"/api/v1/test-cases/{case['id']}/scripts", headers=headers, json={"code": broken}).json()
    url = "/api/v1/scripts/" + draft["id"]
    assert client.post(url + "/validate", headers=headers).status_code == 422
    assert client.post(url + "/approve", headers=headers).status_code == 422
    assert client.post(url + "/validate", headers=headers, json={"code": sample_playwright_script()}).json()["valid"]
    assert client.post(url + "/approve", headers=headers).status_code == 422


def test_cloud_job_requires_owner_identity_and_one_time_claim(client, monkeypatch):
    headers, project, _, case = setup_case(client, "cloud@example.test")
    monkeypatch.setattr(main.app.state, "hosted", True, raising=False)
    owner = client.get("/api/v1/auth/me",headers=headers).json()["id"]
    monkeypatch.setenv("TESTFLOW_ACTIONS_OWNER",owner)
    monkeypatch.setenv("TESTFLOW_HOST_SECRET","test-only")
    monkeypatch.delenv("TESTFLOW_ACTIONS_TOKEN",raising=False)
    path = f"/api/v1/projects/{project['id']}"
    script = client.post(f"/api/v1/test-cases/{case['id']}/scripts", headers=headers,
                         json={"code": sample_playwright_script()}).json()
    url = f"/api/v1/scripts/{script['id']}"
    assert client.post(url + "/approve", headers=headers).status_code == 200
    assert client.get(path + "/scripts",headers=headers).json()[0]["actions"]
    eid = client.post(url + "/execute",headers=headers).json()["id"]
    job = "/actions/" + eid
    assert client.post(job+"/claim",headers=headers).status_code == 403
    monkeypatch.setattr(main.actions, "verify", lambda token, execution: None)
    identity = {"Authorization":"Bearer fake.token.here"}
    claimed = client.post(job+"/claim",headers=identity).json()
    assert claimed["code"] == sample_playwright_script()
    assert client.post(job+"/claim",headers=identity).json()["cancelled"]
    result = {"status":"running","logs":"live progress"}
    assert client.post(job+"/progress",json=result).status_code == 403
    auth = {"Authorization":"Bearer "+claimed["ticket"]}
    assert client.post(job+"/progress",headers=auth,json=result).json()["active"]
    assert client.get(path+"/executions",headers=headers).json()[0]["logs"] == "live progress"
    result.update(status="failed",failed=1,total=1,screenshot="iVBORw0KGgo=")
    assert client.post(job+"/progress",headers=auth,json=result).json()["active"]
    assert not client.post(job+"/progress",headers=auth,json=result).json()["active"]
    assert client.get(path+"/executions/"+eid+"/screenshot",headers=headers).status_code == 200

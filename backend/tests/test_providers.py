import json
import pytest
from app import providers
from app.database import db
from conftest import register, create_project, create_requirement, sample_generated_cases, sample_playwright_script

URL = "/api/v1/ai-settings"


def test_default_account_isolation_and_removal(client, monkeypatch):
    assert client.get(URL).status_code == 401
    account, a = register(client, "alpha@example.test")
    _, b = register(client, "beta@example.test")
    assert client.get(URL, headers=a).json()["provider"] == "gemini"
    assert client.post(URL, headers=a, json={"provider": "gemini"}).status_code == 503
    monkeypatch.setenv("AI_ENV_USER_ID", account["user"]["id"])
    monkeypatch.setenv("GEMINI_API_KEY", "admin-secret")
    assert client.get(URL, headers=a).json()["profiles"]["gemini"]["server_key"]
    assert not client.get(URL, headers=b).json()["profiles"]["gemini"]["server_key"]
    payload = {"provider": "deepseek", "api_key": "saved-secret", "model": "deepseek-flash"}
    result = client.put(URL, json=payload, headers=a)
    assert result.status_code == 200 and "saved-secret" not in result.text and "admin-secret" not in result.text
    with db() as c:
        assert "saved-secret" not in c.execute("SELECT profiles FROM ai_settings").scalar()
    assert client.get(URL, headers=b).json()["provider"] == "gemini"
    assert not client.get(URL, headers=b).json()["profiles"]["deepseek"]["saved_key"]
    client.put(URL, headers=a, json={"provider": "ollama"})
    assert client.get(URL, headers=a).json()["profiles"]["deepseek"]["saved_key"]
    result = client.put(URL, headers=a, json={"provider": "deepseek", "remove_key": True})
    assert not result.json()["profiles"]["deepseek"]["saved_key"]
    assert client.post(URL, headers=a, json={"provider": "deepseek"}).status_code == 503
    assert client.put(URL, headers=a, json={"provider":"ollama","model":"https://example.org"}).status_code == 422


@pytest.mark.parametrize("provider,host", [
    ("gemini", "generativelanguage.googleapis.com"),
    ("openai", "api.openai.com"),
    ("deepseek", "api.deepseek.com"),
    ("ollama", "127.0.0.1:11434"),
])
def test_all_flows(client, monkeypatch, provider, host):
    _, headers = register(client, "provider@example.test")
    project = create_project(client, headers)
    requirement = create_requirement(client, headers, project["id"])
    body = {"provider": provider}
    if provider != "ollama":
        body["api_key"] = "test-secret"
    replies = iter(["OK", "Chat response", json.dumps({"test_cases":sample_generated_cases()}),
                    json.dumps({"code":sample_playwright_script()}), "broken JSON"])
    calls = []

    def post(url, data, auth, timeout):
        assert host in url and "test-secret" not in url + json.dumps(data)
        if provider == "ollama":
            assert not auth
        else:
            assert "test-secret" in str(auth)
        calls.append(data)
        reply = next(replies)
        if provider == "gemini":
            return {"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":reply}]}}]}
        if provider == "openai":
            return {"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":reply}]}]}
        if provider == "deepseek":
            return {"choices":[{"finish_reason":"stop","message":{"content":reply}}]}
        return {"message":{"content":reply},"done":True}

    monkeypatch.setattr(providers, "_post", post)
    assert client.post(URL, json=body, headers=headers).json()["ok"]
    assert client.get(URL, headers=headers).json()["provider"] == "gemini"
    assert client.put(URL, json=body, headers=headers).json()["provider"] == provider
    chat = client.post(f"/api/v1/projects/{project['id']}/analyze", headers=headers,json={"message":"help"})
    assert chat.json()["answer"] == "Chat response"
    route = f"/api/v1/requirements/{requirement['id']}"
    generated = client.post(route + "/generate-test-cases", headers=headers).json()
    assert len(generated) == 4
    case = "/api/v1/test-cases/" + generated[0]["id"]
    client.patch(case, headers=headers, json={"status":"Approved"})
    assert client.post(case + "/generate-script", headers=headers).json()["status"] == "Draft"
    assert client.post(route + "/generate-test-cases", headers=headers).status_code == 502
    assert len(client.get(route + "/test-cases", headers=headers).json()) == 4
    assert "test_cases" in json.dumps(calls[2])
    assert "approved_test_case" in json.dumps(calls[3])
    assert "approved_test_case" not in json.dumps(calls[0])

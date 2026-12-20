import json

from app import providers
from app.database import db
from conftest import create_project, create_requirement, install_openai_response, register, sample_generated_cases


def test_reviews(client, monkeypatch):
    _, headers = register(client, "review@example.test")
    _, other = register(client, "other@example.test")
    project = create_project(client, headers)
    req = create_requirement(client, headers, project["id"])
    path = f"/api/v1/requirements/{req['id']}/analyze"
    project_path = f"/api/v1/projects/{project['id']}"
    failure = project_path + "/executions/example/investigate"
    with db() as c:
        c.execute("""INSERT INTO executions(id,project_id,status,passed,failed,total,summary,created_at,logs)
                     VALUES(?,?,?,?,?,?,?,?,?)""", ("example", project["id"], "failed", 0, 1, 1, "Timeout", "2026-12-18", "Authorization: Bearer private-value"))
    for url in (path, failure):
        assert client.post(url, headers=other).status_code == 404
    def answer(config, instructions, prompt, limit, output):
        assert "private-value" not in prompt
        if output["name"] == "FailureReview":
            return json.dumps(dict(classification="Unknown", evidence=["Timeout"], probable_cause="Slow request",
                uncertainty="No trace", investigation_steps=["Check timing"], suggested_fix="Wait for completion"))
        return json.dumps(dict(functional_requirements=["Checkout"], business_rules=[], acceptance_criteria=[],
                               preconditions=[], expected_outcomes=[], clarification_needed=["What is success?"]))
    monkeypatch.setattr(providers, "complete", answer)
    assert client.post(path, headers=headers).json()["clarification_needed"]
    assert client.post(failure, headers=headers).json()["classification"] == "Unknown"
    monkeypatch.setattr(providers, "complete", lambda *args: "{}")
    assert client.post(path, headers=headers).status_code == 502
    assert client.post(failure, headers=headers).status_code == 502


def test_coverage_and_duplicates(client, monkeypatch):
    _, headers = register(client, "mapping@example.test")
    project = create_project(client, headers)
    req = create_requirement(client, headers, project["id"])
    path = f"/api/v1/requirements/{req['id']}"
    report = f"/api/v1/projects/{project['id']}/reports"
    assert client.get(report, headers=headers).json()["mapping"][0]["total"] == 0
    install_openai_response(monkeypatch, {"test_cases": sample_generated_cases()})
    created = client.post(path + "/generate-test-cases", headers=headers).json()
    assert len(created) == 4
    assert client.post(path + "/generate-test-cases", headers=headers).json() == []
    assert client.get(report, headers=headers).json()["mapping"][0]["drafts"] == 4
    assert client.delete(path, headers=headers).status_code == 204
    with db() as c:
        assert not c.execute("SELECT id FROM test_cases WHERE requirement_id=?", (req["id"],)).fetchall()



def test_agent_stream_and_project_scope(client, monkeypatch):
    _, headers = register(client, "agent@example.test")
    _, other = register(client, "stranger@example.test")
    project = create_project(client, headers)
    with db() as c:
        c.execute("INSERT INTO repositories VALUES(?,?,?,?,?)", ("repo", project["id"], "example/demo", "main", "today"))
        for path in ["ui/Login.tsx", "dist/Login.js", "credentials.json", "package-lock.json"]:
            c.execute("INSERT INTO repository_files(id,repository_id,path,content) VALUES(?,?,?,?)", (path, "repo", path, "login component"))
    body = {"runId": "r", "threadId": "t", "messages": [{"role": "user", "content": "login"}],
            "forwardedProps": {"projectId": project["id"], "includeSource": True}}
    assert client.post("/api/v1/agent", headers=other, json=body).status_code == 404
    monkeypatch.setattr(providers, "server_key", lambda user, provider: "test")
    prompts = []
    def reply(config, instructions, prompt):
        prompts.append(json.loads(prompt))
        yield "Hello"
        yield " there"
    monkeypatch.setattr(providers, "stream", reply)
    response = client.post("/api/v1/agent", headers=headers, json=body)
    assert response.headers["content-type"].startswith("text/event-stream")
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line]
    assert events[0]["type"] == "RUN_STARTED" and events[-1]["type"] == "RUN_FINISHED"
    assert [e["delta"] for e in events if "delta" in e] == ["Hello", " there"]
    assert events[1]["value"]["sources"] == ["example/demo/ui/Login.tsx"]
    body["forwardedProps"]["includeSource"] = False
    client.post("/api/v1/agent", headers=headers, json=body)
    assert not prompts[-1]["sources"]
    monkeypatch.setattr(providers, "stream", lambda *a: iter([]))
    assert "RUN_ERROR" in client.post("/api/v1/agent", headers=headers, json=body).text


def test_provider_streams(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    import pytest
    from fastapi import HTTPException
    samples = {
        "gemini": [{"candidates":[{"content":{"parts":[{"text":"Hi"}]}, "finishReason":"STOP"}]}],
        "deepseek": [{"choices":[{"delta":{"content":"Hi"},"finish_reason":"stop"}]}],
        "ollama": [{"message":{"content":"Hi"},"done":True}],
        "openai": [{"type":"response.output_text.delta","delta":"Hi"},{"type":"response.completed"}],
    }
    for name, frames in samples.items():
        @contextmanager
        def transport(url, payload, headers, timeout):
            prefix = "" if name == "ollama" else "data: "
            yield [(prefix + json.dumps(frame)).encode() for frame in frames]
        monkeypatch.setattr(providers, "_response", transport)
        config = SimpleNamespace(provider=name, key="test", model="model")
        assert "".join(providers.stream(config, "instructions", "test")) == "Hi"
        frames.clear()
        with pytest.raises(HTTPException):
            list(providers.stream(config, "instructions", "test"))


def test_github_owner_and_refresh(client, monkeypatch):
    from app import github
    from fastapi import HTTPException
    account, headers = register(client, "repo@example.test")
    _, other = register(client, "outside@example.test")
    project = create_project(client, headers)
    monkeypatch.setenv("GITHUB_USER_ID", account["user"]["id"])
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    content = [b"first login"]
    def fetch(path, token, raw=False):
        assert token == "test-token"
        if path.startswith("user/repos"):
            return [{"full_name":"sample/app"}]
        if raw:
            assert path.endswith("/git/blobs/allowed")
            if not content:
                raise HTTPException(502, "offline")
            return content[0]
        if "/git/trees/" in path:
            return {"tree":[{"type":"blob","path":name,"sha":sha} for name,sha in
                [("login.ts","allowed"), ("node_modules/lib.js","ignored"),("secret.yaml","ignored")]]}
        return {"default_branch":"main"}
    monkeypatch.setattr(github, "fetch", fetch)
    listing = "/api/v1/github/repositories"
    assert not client.get(listing, headers=other).json()["connected"]
    assert client.get(listing, headers=headers).json()["repositories"] == ["sample/app"]
    url = f"/api/v1/projects/{project['id']}/repositories"
    repo = client.post(url, headers=headers, json={"url":"https://github.com/sample/app"}).json()
    assert repo["file_count"] == 1
    path = "/api/v1/repositories/" + repo["id"]
    assert client.post(path + "/index", headers=other).status_code == 404
    content[0] = b"new login flow"
    assert client.post(path + "/index", headers=headers).json()["file_count"] == 1
    content.clear()
    assert client.post(path + "/index", headers=headers).status_code == 502
    assert "new login" in client.get(path + "/search?q=login", headers=headers).json()[0]["snippet"]

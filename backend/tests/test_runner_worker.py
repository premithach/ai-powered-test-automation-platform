from runner import worker


def test_local_results_and_screenshot(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "never-forward")
    result = worker.run_local("""
        import { test, expect } from '@playwright/test';
        test('pass', async ({page}) => {
          expect(process.env.OPENAI_API_KEY).toBeUndefined();
          await page.setContent('<h1>Ready</h1>');
          await expect(page.locator('h1')).toHaveText('Ready');
          console.log('browser ready');
        });
        test('fail', async ({page}) => {
          await page.setContent('<h1>Oops</h1>');
          expect(1).toBe(2);
        });
    """)
    assert result["status"] == "failed", result["logs"]
    assert result["passed"] == result["failed"] == 1
    assert result["total"] == 2
    assert "browser ready" in result["logs"]
    assert result["screenshot"].startswith(b"\x89PNG")


def test_timeout(monkeypatch):
    monkeypatch.setattr(worker, "TIMEOUT", 1)
    assert worker.run_local("while(true) {}")["status"] == "timed_out"


def test_manual_script_to_browser(client, monkeypatch):
    from conftest import register, create_project, create_requirement, create_test_case
    account, headers = register(client, "local@example.test")
    project = create_project(client, headers)
    requirement = create_requirement(client, headers, project["id"])
    case = create_test_case(client, headers, requirement["id"])
    path = "/api/v1/test-cases/" + case["id"]
    body = {"code": """import { test, expect } from '@playwright/test';
        test('local', async ({page}) => {
            await page.setContent('<title>Local</title>');
            await expect(page).toHaveTitle('Local');
        });"""}
    assert client.post(path + "/scripts", headers=headers, json=body).status_code == 409
    client.patch(path, headers=headers, json={"status": "Approved"})
    script = client.post(path + "/scripts", headers=headers, json=body).json()
    route = "/api/v1/scripts/" + script["id"]
    client.post(route + "/approve", headers=headers)
    monkeypatch.setenv("LOCAL_RUNNER_USER_ID", account["user"]["id"])
    monkeypatch.setenv("EXECUTION_RUNNER_ENABLED", "true")
    assert client.post(route + "/execute", headers=headers).json()["status"] == "queued"
    assert worker.process_one()
    history = "/api/v1/projects/" + project["id"] + "/executions"
    run = client.get(history, headers=headers).json()[0]
    assert run["status"] == "passed", run["logs"]
    assert run["passed"] == 1

    assert client.post(history + "/" + run["id"] + "/cancel", headers=headers).status_code == 409
    queued = client.post(route + "/execute", headers=headers).json()
    cancel = history + "/" + queued["id"] + "/cancel"
    assert client.post(cancel, headers=headers).json()["status"] == "cancelled"
    assert not worker.claim_execution()

    queued = client.post(route + "/execute", headers=headers).json()
    cancel = history + "/" + queued["id"] + "/cancel"
    def interrupt(code, progress):
        response = client.post(cancel, headers=headers)
        assert response.json()["status"] == "cancelling"
        assert progress("test", 20) is False
        return dict(status="passed", passed=1, failed=0, total=1, logs="", error="", duration_ms=30, screenshot=None)
    monkeypatch.setattr(worker, "run_local", interrupt)
    assert worker.process_one()
    assert client.get(history, headers=headers).json()[0]["status"] == "cancelled"


def test_worker_stops_on_cancellation(monkeypatch):
    monkeypatch.setattr(worker, "TIMEOUT", 15)
    result = worker.run_local("while(true) {}", lambda logs, elapsed: False)
    assert result["duration_ms"] < 14000


def test_cross_browser_diagnostics():
    import os
    import pytest
    if not os.getenv("TEST_ALL_BROWSERS"):
        pytest.skip("Set TEST_ALL_BROWSERS=1 with Chromium, Firefox and WebKit installed")
    for browser in ("chromium", "firefox", "webkit"):
        result = worker.run_local("""
          import { test, expect } from '@playwright/test'
          test('diagnostics', async ({page})=>{
            const title: string = "Local"
            await page.route('https://sample.invalid/**', route=>route.fulfill({status:404,body:'absent'}))
            await page.goto('https://sample.invalid/test?credential=hidden')
            await page.setContent('<title>Local</title><script>console.error("test-error")</script>')
            await expect(page).toHaveTitle(title)
          })
        """, browser=browser, options={"record":True})
        assert result["trace"] and result["trace"].startswith(b"PK")
        assert result["video"] and result["video"].startswith(b"\x1aE")
        assert result["status"] == "passed", result["logs"]
        assert "[http] 404" in result["logs"]
        assert "test-error" in result["logs"]

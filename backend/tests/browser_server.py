"""Disposable loopback-only API fixture for the full Playwright journey."""
import json
import os
from pathlib import Path
import sys
import tempfile

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    with tempfile.TemporaryDirectory() as temp:
        os.environ["DATABASE_URL"] = "sqlite:///" + (Path(temp) / "fixture.db").as_posix()
        os.environ["EXECUTION_RUNNER_ENABLED"] = "false"
        os.environ["GITHUB_TOKEN"] = ""
        from app import main as api, providers, github
        from app.database import get_engine
        from app.models import Base
        from conftest import sample_generated_cases
        from runner import worker
        from starlette.background import BackgroundTask
        Base.metadata.create_all(get_engine())

        def reply(config, instructions, prompt, limit, output, **kwargs):
            case = sample_generated_cases()[0]
            if "original" in json.loads(prompt):
                return json.dumps({**case,"title":"Revised recovery"})
            if "test_cases" in output["schema"]["properties"]:
                return json.dumps({"test_cases":sample_generated_cases()})
            return json.dumps({"code": """import {test, expect} from '@playwright/test'
              test('recovery', async ({page})=>{
                const heading:string = 'Recovery'
                await page.setContent('<h1>Recovery</h1>')
                await expect(page.getByRole('heading')).toHaveText(heading)
              })"""})

        run_local = worker.run_local
        def safe_run(code, *args, **kwargs):
            if code != json.loads(reply(None, "", "{}", 1, {"schema":{"properties":{}}}))["code"]:
                raise ValueError("Unexpected fixture script")
            return run_local(code, *args, **kwargs)
        worker.run_local = safe_run
        providers.complete = reply
        github.snapshot = lambda name, token: ("main", [("index.ts","export const title = 'Recovery'")])

        @api.app.middleware("http")
        async def fixture(request, call_next):
            if request.url.path.endswith("/execute"):
                # Only run the fixture's exact constant script, never an arbitrary request.
                ident = request.url.path.split("/")[-2]
                record = api.row("SELECT code FROM scripts WHERE id=?", (ident,))
                expected = json.loads(reply(None, "", "{}", 1, {"schema":{"properties":{}}}))["code"]
                if not record or record["code"] != expected:
                    return api.JSONResponse({"detail":"Unexpected script"}, status_code=409)
                owner = api.row("SELECT id FROM users WHERE email=?", ("journey@example.test",))
                os.environ["LOCAL_RUNNER_USER_ID"] = owner["id"]
                os.environ["EXECUTION_RUNNER_ENABLED"] = "true"
            response = await call_next(request)
            if request.url.path.endswith("/execute") and response.status_code == 202:
                response.background = BackgroundTask(worker.process_one)
            return response

        uvicorn.run(api.app,host="127.0.0.1",port=8467,access_log=False)


if __name__ == "__main__":
    main()

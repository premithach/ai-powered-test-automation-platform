"""Single local worker for reviewed, trusted Playwright scripts."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

from dotenv import load_dotenv
from app.database import db

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT.parent / ".env")
from runner.playwright_job import CLI, TIMEOUT, run_local as run_job


def run_local(code, progress=None, browser="chromium", options=None):
    return run_job(code, progress, browser, timeout=TIMEOUT,options=options)


def claim_execution():
    owner = os.getenv("LOCAL_RUNNER_USER_ID")
    if not owner or os.getenv("EXECUTION_RUNNER_ENABLED", "").lower() != "true":
        return None
    with db() as c:
        job = c.execute("""
            SELECT e.id,e.options,e.browser,e.code_hash,s.code,s.status script_status,t.status case_status
            FROM executions e JOIN projects p ON p.id=e.project_id
            LEFT JOIN scripts s ON s.id=e.script_id
            LEFT JOIN test_cases t ON t.id=s.test_case_id
            WHERE e.status='queued' AND p.owner_id=? ORDER BY e.created_at LIMIT 1
        """, (owner,)).mappings().first()
        if not job:
            return None
        if (job["script_status"] != "Approved" or job["case_status"] != "Approved"
                or hashlib.sha256(job["code"].encode()).hexdigest() != job["code_hash"]):
            c.execute("UPDATE executions SET status='cancelled',summary='Script or approval changed. Review and run again.' WHERE id=? AND status='queued'", (job["id"],))
            return None
        if c.execute("UPDATE executions SET status='running',summary='Running locally.' WHERE id=? AND status='queued'", (job["id"],)).rowcount:
            return job


def process_one():
    job = claim_execution()
    if not job:
        return False

    def progress(logs, elapsed):
        with db() as c:
            return bool(c.execute("UPDATE executions SET logs=?,duration_ms=? WHERE id=? AND status='running'",
                                  (logs, elapsed, job["id"])).rowcount)

    try:
        kwargs = {"browser":job["browser"]} if job["browser"]!="chromium" else {}
        if job["options"]!="{}":
            kwargs["options"]=json.loads(job["options"])
        result = run_local(job["code"], progress, **kwargs)
    except Exception as exc:
        result = dict(status="runner_error", passed=0, failed=0, total=0, logs="",
                      error=f"Local runner error ({type(exc).__name__}). Check Node and Playwright.",
                      duration_ms=0, screenshot=None)
    with db() as c:
        c.execute("""UPDATE executions SET status=?,passed=?,failed=?,total=?,logs=?,error=?,
                  duration_ms=?,screenshot=?,video=?,trace=?,flaky=?,summary=? WHERE id=? AND status='running'""",
                  tuple(result[k] for k in ("status", "passed", "failed", "total", "logs", "error",
                                             "duration_ms", "screenshot")) +
                  (result.get("video"),result.get("trace"),result.get("flaky",0),f"Local run {result['status'].replace('_', ' ')}.", job["id"]))
        c.execute("""UPDATE executions SET status='cancelled',summary='Cancelled by user.'
                     WHERE id=? AND status='cancelling'""", (job["id"],))
    from app.delivery import deliver
    deliver(job["id"])
    return True


if __name__ == "__main__":
    owner = os.getenv("LOCAL_RUNNER_USER_ID")
    if not owner or os.getenv("EXECUTION_RUNNER_ENABLED", "").lower() != "true":
        raise SystemExit("Configure LOCAL_RUNNER_USER_ID and EXECUTION_RUNNER_ENABLED in backend/.env.")
    if not CLI.exists() or not shutil.which("node") or TIMEOUT <= 0:
        raise SystemExit("Check Node, npm ci in the project root and PLAYWRIGHT_TIMEOUT_SECONDS.")
    # One worker per account. Never replay an interrupted script automatically.
    with db() as connection:
        connection.execute("""UPDATE executions SET status='runner_error',summary='Worker interrupted.'
                            WHERE status='running' AND project_id IN (SELECT id FROM projects WHERE owner_id=?)""", (owner,))
        connection.execute("""UPDATE executions SET status='cancelled',summary='Worker interrupted during cancellation.'
                              WHERE status='cancelling' AND project_id IN (SELECT id FROM projects WHERE owner_id=?)""", (owner,))
    print("Local Playwright worker ready. Run only trusted scripts.")
    from app.plans import tick
    next_check=0
    while True:
        if time.monotonic()>=next_check:
            tick(hosted=False)
            next_check=time.monotonic()+60
        if not process_one():
            time.sleep(1)

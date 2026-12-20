"""Single local worker for reviewed, trusted Playwright scripts."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time

from dotenv import load_dotenv
from app.database import db

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT.parent / ".env")
CLI = ROOT.parents[1] / "node_modules/@playwright/test/cli.js"
TIMEOUT = int(os.getenv("PLAYWRIGHT_TIMEOUT_SECONDS", "60"))


def claim_execution():
    owner = os.getenv("LOCAL_RUNNER_USER_ID")
    if not owner or os.getenv("EXECUTION_RUNNER_ENABLED", "").lower() != "true":
        return None
    with db() as c:
        job = c.execute("""
            SELECT e.id,e.browser,e.code_hash,s.code,s.status script_status,t.status case_status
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


def stop_tree(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()
    process.wait()


def tail(path):
    with path.open("rb") as stream:
        stream.seek(max(0, path.stat().st_size - 64000))
        return re.sub(r"\x1b\[[0-9;]*m", "", stream.read(64000).decode("utf8", "replace")).replace("\0", "")


def run_local(code, progress=None, browser="chromium"):
    if browser not in {"chromium","firefox","webkit"}: raise ValueError("Invalid browser")
    # Keep provider keys and database credentials out of the child environment.
    allowed = {"PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR",
               "LOCALAPPDATA", "APPDATA", "COMSPEC", "PATHEXT", "PLAYWRIGHT_BROWSERS_PATH",
               "PLAYWRIGHT_BASE_URL"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    with tempfile.TemporaryDirectory(dir=ROOT, prefix="run-") as folder:
        work = Path(folder)
        shutil.copy(ROOT / "diagnostics.ts", work)
        (work / "test.spec.ts").write_text("import './diagnostics';\n" + code, encoding="utf8")
        shutil.copy(ROOT / "playwright.config.cjs", work)
        log = work / "run.log"
        start = time.monotonic()
        timed_out = False
        with log.open("wb") as out:
            process = subprocess.Popen([shutil.which("node") or "node", str(CLI), "test",
                                        "--config=playwright.config.cjs", "--browser="+browser],
                                       cwd=work, env=env, stdout=out, stderr=subprocess.STDOUT,
                                       start_new_session=os.name != "nt")
            try:
                while process.poll() is None:
                    remaining = TIMEOUT - (time.monotonic() - start)
                    if remaining <= 0:
                        timed_out = True
                        break
                    try:
                        process.wait(timeout=min(1, remaining))
                    except subprocess.TimeoutExpired:
                        if progress:
                            if progress(tail(log), int((time.monotonic() - start) * 1000)) is False:
                                break
            finally:
                if process.poll() is None:
                    stop_tree(process)
        logs = tail(log)
        try:
            stats = json.loads((work / "report.json").read_text(encoding="utf8"))["stats"]
        except (OSError, ValueError, KeyError):
            stats = {}
        passed = stats.get("expected", 0) + stats.get("flaky", 0)
        failed = stats.get("unexpected", 0)
        total = passed + failed + stats.get("skipped", 0)
        status = ("timed_out" if timed_out else "runner_error" if not stats else
                  "failed" if process.returncode or failed else "passed" if passed else "skipped")
        screenshot = next((f.read_bytes() for f in (work / "results").rglob("*.png")
                           if f.is_file() and not f.is_symlink() and f.stat().st_size <= 2_000_000), None)
        error = {"timed_out": f"Run exceeded {TIMEOUT} seconds.",
                 "runner_error": "Playwright did not produce a report. Check the worker installation.",
                 "failed": "Playwright reported a failure. See the log for details."}.get(status, "")
        return dict(status=status, passed=passed, failed=failed, total=total, logs=logs,
                    error=error, duration_ms=int((time.monotonic() - start) * 1000), screenshot=screenshot)


def process_one():
    job = claim_execution()
    if not job:
        return False

    def progress(logs, elapsed):
        with db() as c:
            return bool(c.execute("UPDATE executions SET logs=?,duration_ms=? WHERE id=? AND status='running'",
                                  (logs, elapsed, job["id"])).rowcount)

    try:
        result = run_local(job["code"], progress, **({"browser": job["browser"]} if job["browser"] != "chromium" else {}))
    except Exception as exc:
        result = dict(status="runner_error", passed=0, failed=0, total=0, logs="",
                      error=f"Local runner error ({type(exc).__name__}). Check Node and Playwright.",
                      duration_ms=0, screenshot=None)
    with db() as c:
        c.execute("""UPDATE executions SET status=?,passed=?,failed=?,total=?,logs=?,error=?,
                  duration_ms=?,screenshot=?,summary=? WHERE id=? AND status='running'""",
                  tuple(result[k] for k in ("status", "passed", "failed", "total", "logs", "error",
                                             "duration_ms", "screenshot")) +
                  (f"Local run {result['status'].replace('_', ' ')}.", job["id"]))
        c.execute("""UPDATE executions SET status='cancelled',summary='Cancelled by user.'
                     WHERE id=? AND status='cancelling'""", (job["id"],))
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
    while True:
        if not process_one():
            time.sleep(1)

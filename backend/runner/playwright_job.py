import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent

CLI = ROOT.parents[1] / "node_modules/@playwright/test/cli.js"
TIMEOUT = int(os.getenv("PLAYWRIGHT_TIMEOUT_SECONDS", "60"))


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


def run_local(code, progress=None, browser="chromium", timeout=TIMEOUT, options=None):
    if browser not in {"chromium","firefox","webkit"}: raise ValueError("Invalid browser")
    # Keep provider keys and database credentials out of the child environment.
    allowed = {"PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR",
               "LOCALAPPDATA", "APPDATA", "COMSPEC", "PATHEXT", "PLAYWRIGHT_BROWSERS_PATH",
               "PLAYWRIGHT_BASE_URL", "TEST_BASE_URL", "TESTFLOW_SCREENSHOTS"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    options=options or {}
    if options.get("url"):
        env["TEST_BASE_URL"]=env["PLAYWRIGHT_BASE_URL"]=options["url"]
    env["TESTFLOW_RETRIES"]=str(options.get("retries",0))
    env["TESTFLOW_RECORD"]="on" if options.get("record") else "off"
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
                    remaining = timeout - (time.monotonic() - start)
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
        error = {"timed_out": f"Run exceeded {timeout} seconds.",
                 "runner_error": "Playwright did not produce a report. Check the worker installation.",
                 "failed": "Playwright reported a failure. See the log for details."}.get(status, "")
        def recording(pattern):
            for path in (work/"results").rglob(pattern):
                if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(work.resolve()):
                    if path.stat().st_size <= 4000000:
                        return path.read_bytes()
            return None

        return dict(video=recording("*.webm"), trace=recording("trace.zip"), flaky=stats.get("flaky",0), status=status, passed=passed, failed=failed, total=total, logs=logs,
                    error=error, duration_ms=int((time.monotonic() - start) * 1000), screenshot=screenshot)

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


def encode_webkit(work, env):
    """Encode sampled page frames with the FFmpeg distributed with Playwright."""
    root = work / "results"
    frames = [f for f in root.rglob("frame-*.jpg") if f.is_file() and not f.is_symlink()
              and f.resolve().is_relative_to(work.resolve()) and re.fullmatch(r"frame-\d+.jpg", f.name)
              and f.stat().st_size <= 500000]
    if not frames:
        return None
    last = max(frames, key=lambda path:path.stat().st_mtime_ns)
    samples = sorted((int(f.stem[6:]),f) for f in frames if f.parent == last.parent)
    home = Path(os.getenv("LOCALAPPDATA", Path.home()/".cache")) if os.name=="nt" else Path.home()/".cache"
    browsers = Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH") or home/"ms-playwright")
    executable = "ffmpeg-win64.exe" if os.name=="nt" else "ffmpeg-mac" if os.sys.platform=="darwin" else "ffmpeg-linux"
    binary = next(browsers.glob("ffmpeg-*/"+executable),None) or shutil.which("ffmpeg")
    if not binary:
        return None
    output=work/"capture.webm"
    with tempfile.TemporaryFile() as stream:
        for index,(timestamp,path) in enumerate(samples):
            frame=path.read_bytes()
            delta=samples[index+1][0]-timestamp if index+1<len(samples) else 1000
            for _ in range(max(1,min(12,round(delta/250)))):
                stream.write(frame)
        stream.seek(0)
        try:
            subprocess.run([str(binary),"-loglevel","error","-f","image2pipe","-framerate","4",
                            "-vcodec","mjpeg","-i","pipe:0","-an","-vcodec","libvpx-vp9","-cpu-used","8",
                            "-deadline","realtime","-pix_fmt","yuv420p","-f","webm",str(output)],
                           stdin=stream,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           env=env,check=True,timeout=20)
        except (OSError, subprocess.SubprocessError):
            return None
    return output.read_bytes() if output.stat().st_size<=4000000 else None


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
    if options.get("record"):
        env["TESTFLOW_SCREENSHOTS"]="on"
    env["TESTFLOW_DATA"]=json.dumps(options.get("data",{}))
    env["TESTFLOW_RECORD"]="on" if options.get("record") else "off"
    capture = browser=="webkit" and options.get("record")
    if capture:
        env["TESTFLOW_PAGE_CAPTURE"]="1"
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

        return dict(video=encode_webkit(work,env) if capture else recording("*.webm"), trace=recording("trace.zip"), flaky=stats.get("flaky",0), status=status, passed=passed, failed=failed, total=total, logs=logs,
                    error=error, duration_ms=int((time.monotonic() - start) * 1000), screenshot=screenshot)

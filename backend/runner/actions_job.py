"""GitHub-hosted supervisor. Only the run ID appears in public workflow metadata."""
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request
import uuid

SITE = "https://testflow-k0bn.onrender.com"
EID = str(uuid.UUID(os.environ["EXECUTION"]))
ROOT = SITE + "/actions/" + EID


def send(url, token, data=None):
    request = urllib.request.Request(url, headers={"Authorization":"Bearer " + token,
        "Content-Type":"application/json"}, data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.load(response)


def main():
    identity = send(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=" +
                    urllib.parse.quote("testflow:" + EID), os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"])
    job = send(ROOT + "/claim", identity["value"], {})
    if job.get("cancelled"):
        return
    ticket = job.pop("ticket")
    lines = "Connected to GitHub Actions on Ubuntu.\n"

    def publish(data):
        data["logs"] = lines + data["logs"]
        for attempt in range(3):
            try:
                return send(ROOT + "/progress", ticket, data)["active"]
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2)

    def stage(message):
        nonlocal lines
        lines += message + "\n"
        return publish(dict(status="running", logs=""))

    browser = job["browser"]
    try:
        if browser not in ("chromium","firefox","webkit"):
            raise ValueError
        if not stage("Preparing " + browser + " and system libraries..."):
            return
        subprocess.run(["npx","playwright","install-deps",browser], check=True, timeout=180)
        isolated = ["sudo","-u","browserjob","env","-i","HOME=/home/browserjob",
                    "PATH=" + os.environ["PATH"],"TEST_BASE_URL=" + SITE,
                    "PLAYWRIGHT_BASE_URL=" + SITE,"TESTFLOW_SCREENSHOTS=on"]
        subprocess.run(isolated + ["node","/opt/testflow/node_modules/@playwright/test/cli.js",
                       "install",browser], cwd="/opt/testflow", check=True, timeout=150)
        if not stage("Browser ready. Starting Playwright..."):
            return
        with subprocess.Popen(isolated + ["python3","-u","backend/runner/isolated.py"],
                              cwd="/opt/testflow", stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True) as process:
            json.dump(job,process.stdin)
            process.stdin.close()
            for line in process.stdout:
                event = json.loads(line)
                if not publish(event):
                    process.terminate()
                    return
                if event["status"] != "running":
                    if event["status"] != "passed":
                        raise SystemExit(1)
                    return
            raise RuntimeError
    except Exception:
        publish(dict(status="runner_error", logs="Runner setup or execution failed.",
                     error="Check the GitHub Actions job for installation errors."))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()

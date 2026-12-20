"""Runs as the unprivileged browserjob account with no GitHub credentials."""
import base64
import json
import sys

from playwright_job import run_local


def update(logs, elapsed):
    print(json.dumps(dict(status="running", logs=logs, duration_ms=elapsed)), flush=True)


if __name__ == "__main__":
    job = json.load(sys.stdin)
    result = run_local(job["code"], update, job["browser"])
    if result["screenshot"]:
        result["screenshot"] = base64.b64encode(result["screenshot"]).decode()
    print(json.dumps(result), flush=True)

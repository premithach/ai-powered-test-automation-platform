"""Single-origin hosted demo. Never start a worker on the web service."""
import base64
import hashlib
import os
from pathlib import Path

from fastapi.staticfiles import StaticFiles


def create_app():
    secret = os.environ.get("TESTFLOW_HOST_SECRET", "")
    if len(secret) < 32 or not os.environ.get("DATABASE_URL"):
        raise RuntimeError("Set DATABASE_URL and a persistent random TESTFLOW_HOST_SECRET")
    os.environ["AI_SETTINGS_KEY"] = base64.urlsafe_b64encode(
        hashlib.sha256(secret.encode()).digest()
    ).decode()
    os.environ["EXECUTION_RUNNER_ENABLED"] = "false"
    from app.main import app
    app.state.hosted = True

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()

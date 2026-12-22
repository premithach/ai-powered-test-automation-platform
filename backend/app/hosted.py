"""Single-origin hosted demo. Never start a worker on the web service."""
import base64
import hashlib
import os
from pathlib import Path

from fastapi.staticfiles import StaticFiles


def create_app():
    secret = os.environ.get("TESTFLOW_HOST_SECRET", "")
    if len(secret) < 32 or not (os.getenv("TESTFLOW_PRIMARY_URL") or os.getenv("DATABASE_URL")):
        raise RuntimeError("Set DATABASE_URL and a persistent random TESTFLOW_HOST_SECRET")
    os.environ["AI_SETTINGS_KEY"] = base64.urlsafe_b64encode(
        hashlib.sha256(secret.encode()).digest()
    ).decode()
    os.environ["EXECUTION_RUNNER_ENABLED"] = "false"
    # Existing Render services do not always sync new Blueprint variables.
    # Bind the demo owner only to this deployment. An explicit empty override disables it.
    if os.getenv("RENDER_SERVICE_ID") == "srv-dcjrhfl9el5s73aljc70" or os.getenv("RENDER_EXTERNAL_HOSTNAME") == "testflow-k0bn.onrender.com":
        os.environ.setdefault("TESTFLOW_ACTIONS_OWNER", "06b56acb-5bc1-4d12-a275-f85a8347b0b5")
    from app.main import app
    from app.cutover import migrate
    migrate()
    app.state.hosted = True

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    return app


app = create_app()

"""Trusted GitHub Actions runner. No account session or repository token enters a job."""
import base64
import json
from app.delivery import deliver
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Literal

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.database import db

router = APIRouter()
REPO = "premithach/ai-powered-test-automation-platform"
ISSUER = "https://token.actions.githubusercontent.com"
KEYS = jwt.PyJWKClient(ISSUER + "/.well-known/jwks", timeout=8)
WORKFLOW = REPO + "/.github/workflows/testflow.yml@refs/heads/main"


def enabled(user):
    return bool(user and user == os.getenv("TESTFLOW_ACTIONS_OWNER"))


def expire():
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    with db() as c:
        c.execute("""UPDATE executions SET status='timed_out',summary='GitHub Actions did not finish within 15 minutes.'
                     WHERE created_at<? AND status IN ('queued','running','cancelling')""", (cutoff,))


@router.get("/api/v1/dispatch-queue")
def pending(request: Request):
    user = request.state.user_id
    if not getattr(request.app.state, "hosted", False) or not enabled(user):
        raise HTTPException(403)
    if os.getenv("TESTFLOW_ACTIONS_TOKEN"):
        return {"direct": True, "ids":[]}
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    with db() as c:
        ids = c.execute("""SELECT e.id FROM executions e JOIN projects p ON p.id=e.project_id
            WHERE p.owner_id=? AND e.status='queued' AND e.created_at>=? ORDER BY e.created_at""",
            (user,cutoff)).scalars().all()
    return {"direct":False,"ids":ids}


def dispatch(eid):
    token = os.getenv("TESTFLOW_ACTIONS_TOKEN")
    if not token:
        return
    try:
        result = httpx.post(f"https://api.github.com/repos/{REPO}/actions/workflows/testflow.yml/dispatches",
            headers={"Authorization": "Bearer " + token},
            json={"ref":"main","inputs":{"execution":eid}}, timeout=12)
        result.raise_for_status()
    except httpx.HTTPError:
        with db() as c:
            c.execute("""UPDATE executions SET status='runner_error',summary='GitHub dispatch failed. Check Actions permissions.'
                         WHERE id=? AND status='queued'""", (eid,))


def verify(token, eid, scheduler=False, ci=False):
    if token.count(".") != 2:
        raise HTTPException(403, "Missing runner identity")
    expected = WORKFLOW.replace("testflow.yml","schedule.yml") if scheduler else WORKFLOW
    events = ("schedule","workflow_dispatch") if scheduler else ("workflow_dispatch",)
    if ci:
        expected = WORKFLOW.replace("testflow.yml","quality.yml")
        events = ("push","pull_request_target")
    try:
        key = KEYS.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], issuer=ISSUER,
                            audience="testflow:" + eid, options={"require":["exp","iat"]})
    except jwt.PyJWTError:
        raise HTTPException(403, "Invalid runner identity") from None
    if (claims.get("workflow_ref") != expected or claims.get("repository_id") != "1478924781"
            or claims.get("event_name") not in events or claims.get("ref") != "refs/heads/main"
            or claims.get("repository") != REPO or claims.get("job_workflow_ref", expected) != expected):
        raise HTTPException(403, "Unexpected workflow")
    return claims


def ticket(eid):
    return hmac.new(os.environ["TESTFLOW_HOST_SECRET"].encode(), ("job:" + eid).encode(), hashlib.sha256).hexdigest()


@router.post("/actions/{eid}/claim")
def claim(eid: str, request: Request):
    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not getattr(request.app.state, "hosted", False) or token.count(".") != 2:
        raise HTTPException(403)
    verify(token, eid)
    expire()
    with db() as c:
        record = c.execute("""SELECT e.script_snapshot,e.browser,e.options FROM executions e
            JOIN projects p ON p.id=e.project_id JOIN scripts s ON s.id=e.script_id
            JOIN test_cases t ON t.id=s.test_case_id WHERE e.id=? AND p.owner_id=?
            AND e.status='queued' AND s.code=e.script_snapshot AND s.status='Approved'
            AND t.status='Approved' AND p.archived_at=''""", (eid,os.getenv("TESTFLOW_ACTIONS_OWNER"))).first()
        if not record:
            c.execute("UPDATE executions SET status='cancelled',summary='Approval or script changed.' WHERE id=? AND status='queued'", (eid,))
            return {"cancelled":True}
        if not c.execute("""UPDATE executions SET status='running',summary='Running on GitHub Actions.',
                          logs='GitHub Actions connected.' WHERE id=? AND status='queued'""",(eid,)).rowcount:
            raise HTTPException(409)
    return {"code":record[0],"browser":record[1],"options":json.loads(record[2]),"ticket":ticket(eid)}


class Progress(BaseModel):
    video: str | None = Field(None,max_length=5400000)
    trace: str | None = Field(None,max_length=5400000)
    flaky: int = Field(0,ge=0,le=100000)
    status: Literal["running","passed","failed","timed_out","runner_error","skipped"]
    logs: str = Field(max_length=70000)
    duration_ms: int = Field(0, ge=0, le=900000)
    screenshot: str | None = Field(None, max_length=2700000)
    error: str = Field("",max_length=1000)
    passed: int = Field(0,ge=0,le=100000)
    failed: int = Field(0,ge=0,le=100000)
    total: int = Field(0,ge=0,le=100000)


@router.post("/actions/{eid}/progress")
def progress(eid: str, body: Progress, request: Request):
    if not getattr(request.app.state,"hosted",False) or not hmac.compare_digest(
            request.headers.get("authorization","").encode(), ("Bearer "+ticket(eid)).encode()):
        raise HTTPException(403)
    png = None
    if body.screenshot:
        try:
            png = base64.b64decode(body.screenshot, validate=True)
            if not png.startswith(b"\x89PNG\r\n\x1a\n") or len(png)>2000000:
                raise ValueError
        except ValueError:
            raise HTTPException(422, "Invalid PNG") from None
    def decode(value, prefix):
        if not value:
            return None
        try:
            data=base64.b64decode(value,validate=True)
            if len(data)>4000000 or not data.startswith(prefix):
                raise ValueError
            return data
        except ValueError:
            raise HTTPException(422,"Invalid recording") from None
    video=decode(body.video,b"\x1aE\xdf\xa3")
    trace=decode(body.trace,b"PK")
    summary = "GitHub Actions · " + body.status.replace("_"," ")
    with db() as c:
        changed = c.execute("""UPDATE executions SET status=?,summary=?,logs=?,duration_ms=?,screenshot=?,
            video=?,trace=?,flaky=?,error=?,passed=?,failed=?,total=? WHERE id=? AND status='running'""",
            (body.status,summary,body.logs.replace("\0",""),body.duration_ms,png,video,trace,body.flaky,body.error,
             body.passed,body.failed,body.total,eid))
    if changed.rowcount and body.status!="running":
        deliver(eid)
    return {"active":bool(changed.rowcount)}

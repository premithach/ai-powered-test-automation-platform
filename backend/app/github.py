"""Read-only GitHub indexing. Fetch before replacing any existing index."""
import time
import urllib.parse
from app import providers
from app.database import db
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Request
from pydantic import BaseModel, SecretStr

import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request
from urllib.parse import quote, urlparse

from fastapi import HTTPException


def owner_token(user):
    token = saved(user)
    if token:
        try:
            return providers.cipher().decrypt(token.encode()).decode()
        except InvalidToken:
            raise HTTPException(503, "Relink your GitHub account.") from None
    if user != os.getenv("GITHUB_USER_ID"):
        return ""
    return os.getenv("GITHUB_TOKEN", "").strip()


def source_allowed(path):
    parts = path.lower().split("/")
    name = parts[-1]
    return (
        not set(parts) & {"node_modules", "dist", "build", ".git", "vendor", "coverage", "__pycache__", ".."}
        and Path(name).suffix in {".js",".jsx",".ts",".tsx",".py",".html",".css",".vue",".svelte",".json",".md",".yaml",".yml"}
        and not any(re.search(r"(^|[._-])(env|secrets?|credentials?|tokens?|private|generated|lock|min)([._-]|$)", part) for part in parts)
        and name not in {"npm-shrinkwrap.json", "serviceaccount.json"}
    )


def repo_name(url):
    parsed = urlparse(url.strip())
    path = parsed.path.strip("/").removesuffix(".git")
    if (parsed.scheme != "https" or parsed.hostname not in {"github.com","www.github.com"}
            or not re.fullmatch(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+", path)
            or path.split("/")[-1] in {".",".."}):
        raise HTTPException(422, "Enter a GitHub repository URL, such as https://github.com/owner/repo")
    return path


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(path, token, raw=False):
    headers = {"Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json",
               "User-Agent": "testflow-local"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request("https://api.github.com/" + path, headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=15) as response:
            if raw:
                return response.read(100001)
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise HTTPException(404, "GitHub repository or source not found. Check access.") from None
        if exc.code in (401, 403, 429):
            raise HTTPException(503, "Check GitHub permissions and API rate limits.") from None
        raise HTTPException(502, "GitHub could not complete this request.") from None
    except (OSError, ValueError):
        raise HTTPException(502, "Unable to read the GitHub response.") from None


def snapshot(name, token):
    base = "repos/" + name
    branch = fetch(base, token).get("default_branch") or "main"
    tree = fetch(base + "/git/trees/" + quote(branch, safe="") + "?recursive=1", token)
    files = []
    for item in tree.get("tree", []):
        path = item.get("path", "")
        if (item.get("type") != "blob" or item.get("mode") == "120000"
                or item.get("size", 0) > 100000 or not source_allowed(path)):
            continue
        raw = fetch(base + "/git/blobs/" + quote(item["sha"], safe=""), token, raw=True)
        if len(raw) > 100000 or b"\x00" in raw:
            continue
        try:
            files.append((path, raw.decode("utf-8")))
        except UnicodeDecodeError:
            continue
        if len(files) == (100 if token else 45):
            break
    if not files:
        raise HTTPException(422, "No supported source files found. The existing index was left unchanged.")
    return branch, files



# Device codes stay in this single local API process until verified or expired.
router = APIRouter(prefix="/api/v1/auth/github")
pending = {}


def saved(user):
    _, profiles = providers.load(user)
    return profiles.get("github", {}).get("secret")


def store_token(user, token):
    active, profiles = providers.load(user)
    if token:
        profiles["github"] = {"secret":providers.cipher(create=True).encrypt(token.encode()).decode()}
    else:
        profiles.pop("github", None)
    with db() as c:
        c.execute("""INSERT INTO ai_settings(user_id,provider,profiles) VALUES(?,?,?)
                     ON CONFLICT(user_id) DO UPDATE SET profiles=excluded.profiles""",
                  (user, active, json.dumps(profiles)))


def device_post(path, **fields):
    client_id = os.getenv("GITHUB_CLIENT_ID")
    if not client_id:
        raise HTTPException(503, "Configure GITHUB_CLIENT_ID on the server and enable device flow in the GitHub OAuth app.")
    req = urllib.request.Request("https://github.com/login/" + path,
        data=urllib.parse.urlencode({"client_id":client_id,**fields}).encode(), headers={"Accept":"application/json"})
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=15) as response:
            return json.load(response)
    except (OSError, ValueError):
        raise HTTPException(502, "GitHub authorization is unavailable.") from None


@router.post("/start")
def begin(request: Request):
    data = device_post("device/code")
    if not data.get("user_code") or not data.get("device_code"):
        raise HTTPException(502, "Check the GitHub OAuth app and device flow settings.")
    interval = max(5, int(data.get("interval", 5)))
    pending[request.state.user_id] = {"code":data["device_code"], "expires":time.monotonic()+data.get("expires_in",900),
                                      "next":time.monotonic()+interval, "interval":interval}
    return {"code":data["user_code"]}


@router.post("/verify")
def verify(request: Request):
    user = request.state.user_id
    session = pending.get(user)
    if not session or time.monotonic() >= session["expires"]:
        pending.pop(user,None)
        raise HTTPException(409, "The sign-in code expired. Start again.")
    if time.monotonic() < session["next"]:
        raise HTTPException(409, "Please wait a few seconds before checking again.")
    session["next"] = time.monotonic()+session["interval"]
    data = device_post("oauth/access_token",device_code=session["code"],grant_type="urn:ietf:params:oauth:grant-type:device_code")
    if data.get("error") in {"authorization_pending","slow_down"}:
        if data["error"] == "slow_down":
            session["interval"] += 5
            session["next"] = time.monotonic()+session["interval"]
        raise HTTPException(409,"Complete authorization on GitHub and check again.")
    if pending.get(user) is not session:
        raise HTTPException(409,"Start sign-in again.")
    pending.pop(user,None)
    if not data.get("access_token"):
        raise HTTPException(409, "Authorization was declined or expired.")
    store_token(user,data["access_token"])
    return {"linked":True}


@router.delete("", status_code=204)
def unlink(request: Request):
    pending.pop(request.state.user_id,None)
    store_token(request.state.user_id,"")


class RepositoryKey(BaseModel):
    token: SecretStr


@router.post("/token")
def link_private(body: RepositoryKey, request: Request):
    value = body.token.get_secret_value().strip()
    if not re.fullmatch(r"github_pat_[A-Za-z0-9_]{40,250}",value):
        raise HTTPException(422,"Use a fine-grained GitHub personal access token.")
    fetch("user/repos?per_page=1",value)
    store_token(request.state.user_id,value)
    pending.pop(request.state.user_id,None)
    return {"linked":True}

"""User-scoped AI settings and fixed-destination provider transports."""
from contextlib import contextmanager
import json
import time
import logging
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, SecretStr

from app.database import db

router = APIRouter(prefix="/api/v1/ai-settings", tags=["AI settings"])
Provider = Literal["gemini", "openai", "deepseek", "ollama"]
DEFAULT = "gemini"
MODELS = {
    "gemini": "gemini-3.1-flash-lite",
    "openai": "gpt-4o-mini",
    "deepseek": "deepseek-flash",
    "ollama": "qwen2.5-coder:7b",
}
KEY_PATH = Path(__file__).resolve().parents[1] / "data" / ".ai-key"


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Provider
    model: str = ""
    api_key: SecretStr | None = None
    remove_key: bool = False


@dataclass(frozen=True)
class Connection:
    provider: str
    model: str
    key: str = field(repr=False)
    user_id: str = field(default="",repr=False)


def cipher(create=False):
    configured = os.getenv("AI_SETTINGS_KEY")
    try:
        if configured:
            return Fernet(configured.encode())
        if create:
            KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
            try:
                with os.fdopen(os.open(KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
                    f.write(Fernet.generate_key())
            except FileExistsError:
                pass
        return Fernet(KEY_PATH.read_bytes().strip())
    except (ValueError, OSError):
        raise HTTPException(503, "Check AI_SETTINGS_KEY or restore the backend encryption key.") from None


def server_key(user, provider):
    if provider == "ollama" or user != os.getenv("AI_ENV_USER_ID"):
        return ""
    return os.getenv(provider.upper() + "_API_KEY", "").strip()


def load(user):
    with db() as c:
        row = c.execute("SELECT provider,profiles FROM ai_settings WHERE user_id=?", (user,)).mappings().first()
    return (row["provider"], json.loads(row["profiles"])) if row else (DEFAULT, {})


def model_for(provider, profile):
    return profile.get("model") or os.getenv(provider.upper() + "_MODEL") or MODELS[provider]


def resolve(user, selection=None):
    active, profiles = load(user)
    name = selection.provider if selection else active
    profile = profiles.get(name, {})
    model = selection.model.strip() if selection else model_for(name, profile)
    model = model or model_for(name, {})
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,119}", model):
        raise HTTPException(422, "Enter a valid model ID without a URL or spaces.")
    if name == "ollama" and model.lower().endswith(("-cloud", ":cloud")):
        raise HTTPException(422, "Choose an installed local Ollama model.")
    key = selection.api_key.get_secret_value().strip() if selection and selection.api_key else ""
    if key and (name == "ollama" or not re.fullmatch(r"[!-~]{1,512}", key) or selection.remove_key):
        raise HTTPException(422, "Check the API key and provider selection.")
    if not key and name != "ollama":
        if profile.get("secret") and not (selection and selection.remove_key):
            try:
                key = cipher().decrypt(profile["secret"].encode()).decode()
            except InvalidToken:
                raise HTTPException(503, "Saved key unreadable. Replace or remove the key in AI settings.") from None
        else:
            key = server_key(user, name)
    return Connection(name, model, key, user)


@router.get("")
def settings(request: Request):
    user = request.state.user_id
    active, profiles = load(user)
    choices = {}
    for name in MODELS:
        profile = profiles.get(name, {})
        choices[name] = {
            "model": model_for(name, profile),
            "default_model": model_for(name, {}),
            "saved_key": bool(profile.get("secret")),
            "server_key": bool(server_key(user, name)),
        }
    with db() as c:
        usage = c.execute("SELECT provider,calls,reported,tokens,elapsed_ms FROM provider_usage WHERE user_id=?", (user,)).mappings().all()
    return {"provider": active, "profiles": choices, "usage":{r["provider"]:dict(r) for r in usage}}


@router.put("")
def save(body: Selection, request: Request):
    user = request.state.user_id
    config = resolve(user, body)
    _, profiles = load(user)
    profile = profiles.setdefault(config.provider, {})
    profile["model"] = config.model
    if body.remove_key:
        profile.pop("secret", None)
    elif body.api_key and body.api_key.get_secret_value().strip():
        profile["secret"] = cipher(create=True).encrypt(config.key.encode()).decode()
    with db() as c:
        c.execute("""INSERT INTO ai_settings(user_id,provider,profiles) VALUES(?,?,?)
                     ON CONFLICT(user_id) DO UPDATE SET provider=excluded.provider, profiles=excluded.profiles""",
                  (user, config.provider, json.dumps(profiles)))
    return settings(request)


@router.post("")
def check_connection(body: Selection, request: Request):
    config = resolve(request.state.user_id, body)
    complete(config, "You are testing connectivity.", "Reply with OK.", limit=256)
    return {"provider": config.provider, "model": config.model, "ok": True}


@contextmanager
def _response(url, payload, headers, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            yield response
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise HTTPException(429, "AI quota or rate limit reached. Check your provider limits or try later.") from None
        if exc.code in (401, 403):
            raise HTTPException(503, "Provider rejected access. Check your API key and model permissions.") from None
        if exc.code in (408, 504):
            raise HTTPException(504, "The AI provider timed out.") from None
        if exc.code == 402:
            raise HTTPException(502, "The selected provider requires credits.") from None
        if exc.code in (400, 404, 422):
            raise HTTPException(502, "Provider rejected the request. Check the key, model ID and model availability.") from None
        raise HTTPException(502, "The AI provider could not complete this request.") from None
    except (TimeoutError, urllib.error.URLError, OSError) as exc:
        if isinstance(getattr(exc, "reason", exc), TimeoutError):
            raise HTTPException(504, "The AI provider timed out.") from None
        if url.startswith("http://127.0.0.1:11434/"):
            raise HTTPException(503, "Start Ollama on port 11434 and install the selected model.") from None
        raise HTTPException(502, "Could not reach the AI provider.") from None
    except ValueError:
        raise HTTPException(502, "The AI provider returned an unreadable response.") from None


def _post(url, payload, headers, timeout):
    with _response(url, payload, headers, timeout) as response:
        return json.loads(response.read())


def _prepare(config, instructions, prompt, limit, output):
    name, model, key = config.provider, config.model, config.key
    if name != "ollama" and not key:
        raise HTTPException(503, f"Add a key in AI settings or configure {name.upper()}_API_KEY on the backend.")
    headers = {"Authorization": "Bearer " + key} if key else {}
    if name == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {"x-goog-api-key": key}
        options = {"maxOutputTokens": limit}
        if output:
            options.update(responseMimeType="application/json", responseJsonSchema=output["schema"])
        payload = {"systemInstruction": {"parts": [{"text": instructions}]},
                   "contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": options}
    elif name == "openai":
        url = "https://api.openai.com/v1/responses"
        payload = {"model": model, "instructions": instructions, "input": prompt,
                   "max_output_tokens": limit, "store": False}
        if output:
            payload["text"] = {"format": output}
    else:
        local = name == "ollama"
        url = "http://127.0.0.1:11434/api/chat" if local else "https://api.deepseek.com/chat/completions"
        if output:
            instructions += " Return only JSON matching this JSON Schema: " + json.dumps(output["schema"])
        payload = {"model": model, "stream": False, "messages": [
            {"role": "system", "content": instructions}, {"role": "user", "content": prompt}]}
        if local:
            payload["options"] = {"num_predict": limit}
            if output:
                payload["format"] = output["schema"]
        else:
            payload.update(max_tokens=limit, thinking={"type": "disabled"})
            if output:
                payload["response_format"] = {"type": "json_object"}
    return url, payload, headers, 120 if name == "ollama" else 45


def record_usage(config, result, started):
    if not getattr(config,"user_id",None):
        return
    elapsed = round(1000*(time.monotonic()-started))
    try:
        data = result.get("response") or result
        usage = data.get("usage") or data.get("usageMetadata") or {}
        tokens = usage.get("total_tokens",usage.get("totalTokenCount"))
        if config.provider=="ollama" and "eval_count" in data:
            tokens = data["eval_count"] + data.get("prompt_eval_count",0)
        with db() as c:
            c.execute("""INSERT INTO provider_usage(user_id,provider,calls,reported,tokens,elapsed_ms)
                         VALUES(?,?,1,?,?,?) ON CONFLICT(user_id,provider) DO UPDATE SET
                         calls=provider_usage.calls+1, reported=provider_usage.reported+excluded.reported,
                         tokens=provider_usage.tokens+excluded.tokens, elapsed_ms=provider_usage.elapsed_ms+excluded.elapsed_ms""",
                         (config.user_id,config.provider,int(tokens is not None),int(tokens or 0),elapsed))
    except Exception:
        logging.getLogger(__name__).warning("Unable to record provider usage")


def complete(config, instructions, prompt, limit=2048, output=None, image=None):
    name = config.provider
    url, payload, headers, timeout = _prepare(config, instructions, prompt, limit, output)
    if image:
        import base64
        data = base64.b64encode(image).decode("ascii")
        if name == "gemini":
            payload["contents"][0]["parts"].append({"inlineData":{"mimeType":"image/png","data":data}})
        elif name == "openai":
            payload["input"] = [{"role":"user","content":[{"type":"input_text","text":prompt},
                                  {"type":"input_image","image_url":"data:image/png;base64," + data}]}]
        elif name == "ollama":
            payload["messages"][-1]["images"] = [data]
        else:
            raise HTTPException(422, "Choose a vision model in Gemini, OpenAI or Ollama, or deselect the screenshot.")
    started = time.monotonic()
    result = _post(url, payload, headers, timeout)
    try:
        if name == "gemini":
            item = result["candidates"][0]
            if item.get("finishReason") != "STOP":
                raise ValueError()
            text = "".join(p.get("text", "") for p in item["content"]["parts"] if not p.get("thought"))
        elif name == "openai":
            if result.get("status") != "completed":
                raise ValueError()
            text = "".join(p["text"] for item in result["output"] if item.get("type") == "message"
                           for p in item["content"] if p.get("type") == "output_text")
        elif name == "ollama":
            if not result.get("done") or result.get("done_reason") == "length":
                raise ValueError()
            text = result["message"]["content"]
        else:
            choice = result["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ValueError()
            text = choice["message"]["content"]
        if not isinstance(text, str) or not text.strip():
            raise ValueError()
        record_usage(config, result, started)
        return text
    except (ValueError, AttributeError, KeyError, IndexError, TypeError):
        raise HTTPException(502, "The AI provider returned an incomplete or invalid response.") from None


def structured(config, payload):
    return complete(config, payload["instructions"], payload["input"], payload["max_output_tokens"],
                    payload["text"]["format"])


def stream(config, instructions, prompt):
    started = time.monotonic()
    name = config.provider
    url, payload, headers, timeout = _prepare(config, instructions, prompt, 2048, None)
    if name == "gemini":
        url = url.replace(":generateContent", ":streamGenerateContent?alt=sse")
    else:
        payload["stream"] = True
    with _response(url, payload, headers, timeout) as response:
        for raw in response:
            line = raw.decode("utf-8").strip()
            if not line or (name != "ollama" and not line.startswith("data:")):
                continue
            data = line.removeprefix("data:").strip()
            if data == "[DONE]":
                break
            event = json.loads(data)
            if "error" in event:
                break
            if name == "openai":
                if event.get("type") == "response.completed":
                    record_usage(config, event, started)
                    return
                if event.get("type") == "response.output_text.delta":
                    yield event["delta"]
                continue
            if name == "gemini":
                item = (event.get("candidates") or [{}])[0]
                for part in item.get("content", {}).get("parts", []):
                    if not part.get("thought") and part.get("text"):
                        yield part["text"]
                if item.get("finishReason") == "STOP":
                    record_usage(config, event, started)
                    return
            elif name == "ollama":
                yield event.get("message", {}).get("content", "")
                if event.get("done") and event.get("done_reason") != "length":
                    record_usage(config, event, started)
                    return
            else:
                for choice in event.get("choices", []):
                    yield choice.get("delta", {}).get("content") or ""
                    if choice.get("finish_reason") == "stop":
                        record_usage(config, event, started)
                        return
    raise HTTPException(502, "The AI response ended early. Please retry.")

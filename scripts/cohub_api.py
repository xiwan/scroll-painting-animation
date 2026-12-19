#!/usr/bin/env python3
"""Minimal Cohub / Neta Studio client: generate images and music, run vision LLM completions.

Standard library only. Credentials, first match wins:

  1. COHUB_EXECUTION_TOKEN or COHUB_TOKEN environment variable
  2. `cohub auth token` (the official CLI, @neta-art/cohub-cli; inside a Neta / Cohub
     sandbox it is already signed in, elsewhere run `cohub auth login` once)

The token is never printed or written to disk.

Lessons this module encodes (all observed against the live service):
  * completions go through Cloudflare, which kills a non-streamed response after 120 s
    of silence (HTTP 524). Long or image-heavy requests must stream (SSE); `complete()`
    always streams.
  * the completion model id is the bare id (`gpt-6.3-astra`, not `cohub/gpt-6.3-astra`).
  * krea2 accepts only a `size` parameter, each side <= 1024, has no seed, and returns
    the image at 2x the requested size, usually as webp.
  * birefnet-general (background removal) accepts an image URL only, not base64; pass
    it the URL the image model just returned instead of re-uploading the bytes.
  * every generation needs a target Space; the home space is created on first use by
    POST /api/me/spaces/home.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import pathlib
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = os.environ.get("COHUB_BASE_URL", "https://api.cohub.live").rstrip("/")
UA = "scroll-painting-animation/2.0"
_ctx: ssl.SSLContext | None = None


def _tls() -> ssl.SSLContext:
    """Default trust store, with a macOS fallback.

    On macOS, Homebrew/uv Python ships an OpenSSL bundle that lacks the root the API
    host chains to (curl works, Python fails with CERTIFICATE_VERIFY_FAILED). Retry once
    with the system keychain roots exported to a temp file.
    """
    global _ctx
    if _ctx is None:
        _ctx = ssl.create_default_context(cafile=os.environ.get("COHUB_CA_BUNDLE") or None)
    return _ctx


def _macos_fallback() -> bool:
    global _ctx
    if sys.platform != "darwin" or not shutil.which("security"):
        return False
    out = subprocess.run(["security", "find-certificate", "-a", "-p",
                          "/System/Library/Keychains/SystemRootCertificates.keychain"],
                         capture_output=True, text=True)
    if out.returncode or "BEGIN CERTIFICATE" not in out.stdout:
        return False
    path = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "cohub-macos-roots.pem"
    path.write_text(out.stdout)
    _ctx = ssl.create_default_context(cafile=str(path))
    return True


def _open(req, timeout):
    try:
        return urllib.request.urlopen(req, timeout=timeout, context=_tls())
    except urllib.error.URLError as exc:
        if isinstance(getattr(exc, "reason", None), ssl.SSLCertVerificationError) and _macos_fallback():
            return urllib.request.urlopen(req, timeout=timeout, context=_tls())
        raise


class CohubError(RuntimeError):
    pass


class Client:
    def __init__(self):
        self.token = self._token()
        self._space: str | None = os.environ.get("COHUB_SPACE_ID")

    @staticmethod
    def _token() -> str:
        for var in ("COHUB_EXECUTION_TOKEN", "COHUB_TOKEN"):
            if os.environ.get(var):
                return os.environ[var].strip()
        cli = shutil.which("cohub")
        if cli:
            out = subprocess.run([cli, "auth", "token"], capture_output=True, text=True)
            tok = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
            if out.returncode == 0 and tok.count(".") == 2:
                return tok
        raise CohubError("no Cohub credential: set COHUB_EXECUTION_TOKEN, or install "
                         "@neta-art/cohub-cli and run `cohub auth login`")

    # ------------------------------------------------------------------ http
    def call(self, method: str, path: str, body: dict | None = None, timeout: float = 120):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(API + path, data=data, method=method, headers={
            "Authorization": f"Bearer {self.token}", "Content-Type": "application/json",
            "User-Agent": UA})
        try:
            with _open(req, timeout) as resp:
                raw = resp.read().decode()
        except urllib.error.HTTPError as exc:
            raise CohubError(f"HTTP {exc.code} {path}: {exc.read().decode(errors='replace')[:400]}") from None
        return json.loads(raw) if raw else {}

    def home_space(self) -> str:
        if not self._space:
            self._space = self.call("POST", "/api/me/spaces/home")["id"]
        return self._space

    # ------------------------------------------------------------------ generation
    def generate(self, model: str, content: list, parameters: dict | None = None,
                 meta: dict | None = None, timeout: float = 900) -> dict:
        body = {"spaceId": self.home_space(), "model": model, "content": content}
        if parameters:
            body["parameters"] = parameters
        if meta:
            body["meta"] = meta
        created = self.call("POST", "/api/generations", body)
        task = created.get("taskRunId") or created.get("id")
        started = time.time()
        while True:
            run = (self.call("GET", f"/api/tasks/{task}") or {}).get("run", {})
            if run.get("status") == "completed":
                return run.get("result") or {}
            if run.get("status") == "failed":
                raise CohubError(f"{model} failed: {run.get('errorMessage')} (task {task})")
            if time.time() - started > timeout:
                raise CohubError(f"{model} still {run.get('status')} after {timeout:.0f}s (task {task})")
            time.sleep(3)

    @staticmethod
    def urls(result: dict) -> list[str]:
        found: list[str] = []

        def walk(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k in ("url", "uri") and isinstance(v, str) and v.startswith("http"):
                        found.append(v)
                    else:
                        walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(result)
        return found

    # ------------------------------------------------------------------ completions
    def complete(self, model: str, text: str, images: list[str] = (), max_tokens: int = 8000,
                 on_event=None) -> tuple[str, dict]:
        """One user turn (text + optional local images), streamed. Returns (text, usage)."""
        content = [{"type": "text", "text": text}]
        for path in images:
            p = pathlib.Path(path)
            content.append({"type": "image", "source": {
                "type": "base64", "mediaType": mimetypes.guess_type(p.name)[0] or "image/jpeg",
                "data": base64.b64encode(p.read_bytes()).decode()}})
        body = {"model": model.split("/", 1)[-1], "stream": True, "maxTokens": max_tokens,
                "messages": [{"role": "user", "content": content}]}
        req = urllib.request.Request(
            f"{API}/api/spaces/{self.home_space()}/completions", data=json.dumps(body).encode(),
            method="POST", headers={"Authorization": f"Bearer {self.token}",
                                    "Content-Type": "application/json",
                                    "Accept": "text/event-stream", "User-Agent": UA})
        try:
            resp = _open(req, 900)
        except urllib.error.HTTPError as exc:
            raise CohubError(f"HTTP {exc.code} completion: {exc.read().decode(errors='replace')[:400]}") from None
        done, usage, buf = None, {}, ""
        with resp:
            if "text/event-stream" not in resp.headers.get("content-type", ""):
                done = json.loads(resp.read().decode())
            else:
                for raw in resp:
                    buf += raw.decode("utf-8", errors="replace")
                    while "\n\n" in buf:
                        chunk, buf = buf.split("\n\n", 1)
                        data = next((ln[5:].strip() for ln in chunk.splitlines()
                                     if ln.startswith("data:")), None)
                        if not data or data == "[DONE]":
                            continue
                        try:
                            ev = json.loads(data)
                        except ValueError:
                            continue
                        if on_event:
                            on_event(ev)
                        if ev.get("type") == "usage":
                            usage = ev.get("usage") or usage
                        elif ev.get("type") == "error":
                            raise CohubError(f"completion error: {ev}")
                        elif ev.get("type") == "done":
                            done = ev
        if not done:
            raise CohubError("completion stream ended without a result")
        blocks = (done.get("message") or {}).get("content") or []
        return "".join(b.get("text", "") for b in blocks if b.get("type") == "text"), \
            done.get("usage") or usage


def download(url: str, dest: pathlib.Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with _open(req, 300) as resp:
        dest.write_bytes(resp.read())

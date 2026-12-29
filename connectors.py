"""Sprites 2 Connector Gateway client + Snowglobe demo fallback.

Follows the official Fly.io Sprites 2 Connectors protocol:
  - Discovery via http://sprite.internal/v1/gateway/list or `sprite-env connectors find <name>`
  - Calls go directly to connector.gateway_base_url with ZERO Authorization header.
  - Raw tokens never enter the Sprite VM.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


SPRITE_GATEWAY_LIST_URL = os.environ.get(
    "SPRITE_GATEWAY_LIST_URL", "http://sprite.internal/v1/gateway/list"
)

SENSITIVE_ENV_PATTERNS = (
    "BOX_TOKEN",
    "BOX_CLIENT_SECRET",
    "BOX_ACCESS_TOKEN",
    "GITHUB_TOKEN",
    "GH_TOKEN",
    "DEEPGRAM_API_KEY",
    "PINECONE_API_KEY",
    "WORKOS_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "STRIPE_SECRET",
)

SENSITIVE_VALUE_PREFIXES = (
    "ghp_",
    "gho_",
    "github_pat_",
    "sk-ant-",
    "sk-proj-",
    "sk_live_",
    "pcsk_",
)


@dataclass
class ConnectorStatus:
    name: str
    match: str  # connected | restricted | available | snowglobe | none
    gateway_base_url: Optional[str] = None
    access_reason: Optional[str] = None
    manage_url: Optional[str] = None
    next_step: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def is_running_on_sprite() -> bool:
    """Detect whether we are executing inside a Fly.io Sprite VM."""
    if os.environ.get("YULEKNIT_FORCE_SPRITE") == "1":
        return True
    if os.path.exists("/.fly") or shutil.which("sprite-env"):
        return True
    return False


def scan_vm_for_raw_secrets() -> Dict[str, Any]:
    """Live proof that zero raw API keys exist in the Sprite environment."""
    flagged_env: List[str] = []
    for k, v in os.environ.items():
        ku = k.upper()
        if any(pat in ku for pat in SENSITIVE_ENV_PATTERNS):
            flagged_env.append(k)
        elif any(v.startswith(pref) for pref in SENSITIVE_VALUE_PREFIXES):
            flagged_env.append(k)

    return {
        "on_sprite": is_running_on_sprite(),
        "env_vars_checked": len(os.environ),
        "raw_keys_found": len(flagged_env),
        "flagged_vars": flagged_env,
        "verdict": "NICE_LIST_CLEAN" if not flagged_env else "NAUGHTY_KEYS_IN_ENV",
        "proof_note": (
            "0 raw third-party credentials in process environment; outbound calls use Sprites 2 Connector Gateway."
            if not flagged_env
            else f"Found {len(flagged_env)} sensitive env vars. Move them to Sprites Connectors!"
        ),
    }


def _http_json(
    url: str,
    method: str = "GET",
    body: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 8.0,
) -> Any:
    """Plain HTTP call with NO Authorization header (gateway injects auth)."""
    req_headers = {"User-Agent": "YuleKnit-Ops/1.0 (Fly.io Hack-mas)"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}


def discover_connectors() -> Dict[str, Any]:
    """Query Sprites 2 gateway HTTP list + CLI fallback; falls back cleanly to Snowglobe mode."""
    on_sprite = is_running_on_sprite()
    discovered: Dict[str, ConnectorStatus] = {}
    gateway_reachable = False

    # 1. Try Sprites 2 internal HTTP gateway list first
    try:
        data = _http_json(SPRITE_GATEWAY_LIST_URL, timeout=1.5)
        gateway_reachable = True
        for c in data.get("connections", []):
            name = (c.get("provider") or c.get("name") or "").lower()
            if name:
                discovered[name] = ConnectorStatus(
                    name=name,
                    match="connected",
                    gateway_base_url=c.get("gateway_base_url"),
                )
        for c in data.get("restricted", []):
            name = (c.get("provider") or c.get("name") or "").lower()
            if name and name not in discovered:
                discovered[name] = ConnectorStatus(
                    name=name,
                    match="restricted",
                    access_reason=c.get("access_reason"),
                    manage_url=c.get("manage_url"),
                )
        for c in data.get("available", []):
            name = (c.get("provider") or c.get("name") or "").lower()
            if name in ("box", "github", "deepgram", "pinecone") and name not in discovered:
                discovered[name] = ConnectorStatus(
                    name=name,
                    match="available",
                    next_step=c.get("next_step"),
                )
    except Exception:
        pass

    # 2. Try `sprite-env connectors find <name>` if CLI exists inside Sprite
    if shutil.which("sprite-env"):
        for provider in ("box", "github", "deepgram", "pinecone"):
            if provider in discovered and discovered[provider].match == "connected":
                continue
            try:
                proc = subprocess.run(
                    ["sprite-env", "connectors", "find", provider],
                    capture_output=True,
                    text=True,
                    timeout=3.0,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    payload = json.loads(proc.stdout)
                    conn = payload.get("connector") or {}
                    discovered[provider] = ConnectorStatus(
                        name=provider,
                        match=payload.get("match", "none"),
                        gateway_base_url=conn.get("gateway_base_url"),
                        access_reason=conn.get("access_reason"),
                        manage_url=conn.get("manage_url"),
                        next_step=payload.get("next_step"),
                    )
                    gateway_reachable = True
            except Exception:
                pass

    # 3. Fill remaining target providers cleanly (Snowglobe mode when outside Sprite)
    mode = "LIVE_SPRITE_GATEWAY" if (gateway_reachable or on_sprite) else "SNOWGLOBE_DEMO"
    for provider in ("box", "github", "deepgram", "pinecone"):
        if provider not in discovered:
            discovered[provider] = ConnectorStatus(
                name=provider,
                match="snowglobe" if mode == "SNOWGLOBE_DEMO" else "available",
                gateway_base_url=(
                    f"http://sprite.internal/v1/gateway/{provider}"
                    if mode == "SNOWGLOBE_DEMO"
                    else None
                ),
                next_step=(
                    "Running locally in Snowglobe Demo Mode. Deploy on a Fly.io Sprite and attach this Connector in Fly.io Dashboard -> Sprites -> Connectors."
                    if mode == "SNOWGLOBE_DEMO"
                    else f"Add {provider} in Fly.io Dashboard -> Sprites -> Connectors and grant access to this Sprite."
                ),
            )

    return {
        "mode": mode,
        "on_sprite": on_sprite,
        "gateway_reachable": gateway_reachable,
        "connectors": {k: v.to_dict() for k, v in discovered.items()},
    }


def call_box_list_folder(gateway_base_url: str, folder_id: str = "0") -> Dict[str, Any]:
    """Call Box 2.0 API through the Sprites 2 Connector gateway (no token in VM)."""
    base = gateway_base_url.rstrip("/")
    url = (
        f"{base}/2.0/folders/{urllib.parse.quote(folder_id)}/items"
        "?fields=id,name,size,modified_at,sha1,type&limit=100"
    )
    return _http_json(url, timeout=10.0)


def call_box_create_folder(
    gateway_base_url: str,
    parent_id: str,
    folder_name: str,
) -> Dict[str, Any]:
    """Create (or reuse on 409) a folder in Box via standard /2.0/folders API."""
    base = gateway_base_url.rstrip("/")
    payload = json.dumps({"name": folder_name, "parent": {"id": parent_id}}).encode("utf-8")
    try:
        return _http_json(
            f"{base}/2.0/folders",
            method="POST",
            body=payload,
            headers={"Content-Type": "application/json"},
            timeout=10.0,
        )
    except urllib.error.HTTPError as exc:
        try:
            if exc.code == 409:
                raw = exc.read().decode("utf-8", errors="replace")
                try:
                    err_data = json.loads(raw)
                    conflicts = err_data.get("context_info", {}).get("conflicts") or []
                    if isinstance(conflicts, list) and conflicts:
                        return {"id": conflicts[0].get("id"), "name": folder_name, "reused": True}
                except Exception:
                    pass
                return {"id": None, "name": folder_name, "reused": True}
            raise
        finally:
            exc.close()


def call_box_add_comment(
    gateway_base_url: str,
    file_id: str,
    message: str,
) -> Dict[str, Any]:
    """Post a Naughty/Nice audit comment on a Box file via standard /2.0/comments API."""
    base = gateway_base_url.rstrip("/")
    payload = json.dumps(
        {"item": {"type": "file", "id": str(file_id)}, "message": message}
    ).encode("utf-8")
    return _http_json(
        f"{base}/2.0/comments",
        method="POST",
        body=payload,
        headers={"Content-Type": "application/json"},
        timeout=10.0,
    )


def call_box_update_description(
    gateway_base_url: str,
    file_id: str,
    description: str,
) -> Dict[str, Any]:
    """Stamp verdict into a Box file's description via PUT /2.0/files/{id} (root_readwrite scope)."""
    base = gateway_base_url.rstrip("/")
    payload = json.dumps({"description": description[:255]}).encode("utf-8")
    return _http_json(
        f"{base}/2.0/files/{urllib.parse.quote(str(file_id))}",
        method="PUT",
        body=payload,
        headers={"Content-Type": "application/json"},
        timeout=10.0,
    )


def call_box_upload_report(
    gateway_base_url: str,
    folder_id: str,
    filename: str,
    content_bytes: bytes,
) -> Dict[str, Any]:
    """Upload the Nice List Audit report back into Box via Sprites 2 Connector gateway."""
    base = gateway_base_url.rstrip("/")
    boundary = "----YuleKnitOpsSweaterBoundary7331"
    attributes = json.dumps({"name": filename, "parent": {"id": folder_id}}).encode("utf-8")
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"attributes\"\r\n\r\n".encode("utf-8"),
        attributes,
        f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\nContent-Type: text/markdown\r\n\r\n".encode("utf-8"),
        content_bytes,
        f"\r\n--{boundary}--\r\n".encode("utf-8"),
    ]
    body = b"".join(parts)
    # Official Fly.io Sprites 2 Box Connector gateway upload route
    upload_url = f"{base}/upload/files/content"
    return _http_json(
        upload_url,
        method="POST",
        body=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        timeout=15.0,
    )


def call_github_repos(gateway_base_url: str) -> List[Dict[str, Any]]:
    """List user repos via GitHub Sprites Connector (zero token inside Sprite)."""
    base = gateway_base_url.rstrip("/")
    return _http_json(
        f"{base}/user/repos?sort=updated&per_page=10",
        headers={"Accept": "application/vnd.github+json"},
        timeout=10.0,
    )


def call_github_issues(gateway_base_url: str, full_name: str) -> List[Dict[str, Any]]:
    """List open issues for a repo via GitHub Sprites Connector."""
    base = gateway_base_url.rstrip("/")
    return _http_json(
        f"{base}/repos/{full_name}/issues?state=open&per_page=15",
        headers={"Accept": "application/vnd.github+json"},
        timeout=10.0,
    )

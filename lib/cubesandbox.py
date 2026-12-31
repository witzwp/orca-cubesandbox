"""CubeSandbox client. Uses the E2B-compatible HTTP API and CubeProxy."""

from __future__ import annotations

import base64
import json
import os
import struct
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

DEFAULT_API_URL = "http://127.0.0.1:3000"
DEFAULT_COMMAND = "uname -a"
ENVD_PORT = "49983"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class CubeSandboxError(RuntimeError):
    pass


class ClusterConfig(object):
    def __init__(
        self,
        api_url: str,
        proxy_url: str,
        template_id: Optional[str],
        api_key: str,
    ) -> None:
        self.api_url = api_url
        self.proxy_url = proxy_url
        self.template_id = template_id
        self.api_key = api_key


def _env(*names: str) -> str:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value.strip()
    return ""


def _normalize_url(url: str) -> str:
    return url.strip().rstrip("/")


def derive_proxy_url(api_url: str) -> str:
    parsed = urlparse(api_url)
    host = parsed.hostname
    if not host:
        raise CubeSandboxError(
            "cannot derive CubeProxy URL from API URL %s; set E2B_SANDBOX_URL or CUBE_PROXY_URL"
            % api_url
        )
    scheme = "https" if parsed.scheme == "https" else "http"
    if ":" in host:
        host = "[%s]" % host
    return "%s://%s" % (scheme, host)


def resolve_config(
    api_url: Optional[str] = None,
    proxy_url: Optional[str] = None,
    template_id: Optional[str] = None,
) -> ClusterConfig:
    resolved_api = _normalize_url(api_url or _env("E2B_API_URL", "CUBE_API_URL") or DEFAULT_API_URL)
    resolved_proxy = _normalize_url(
        proxy_url or _env("E2B_SANDBOX_URL", "CUBE_PROXY_URL") or derive_proxy_url(resolved_api)
    )
    resolved_template = (template_id or _env("CUBE_TEMPLATE_ID", "E2B_TEMPLATE_ID") or "").strip() or None
    return ClusterConfig(
        api_url=resolved_api,
        proxy_url=resolved_proxy,
        template_id=resolved_template,
        api_key=_env("E2B_API_KEY", "CUBE_API_KEY"),
    )


def _is_local(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in LOCAL_HOSTS


def _opener(url: str) -> urllib.request.OpenerDirector:
    if _is_local(url):
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener()


def _request(
    url: str,
    method: str = "GET",
    data: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 60,
) -> Tuple[int, Dict[str, str], bytes]:
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with _opener(url).open(req, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in exc.headers.items()}, exc.read()
    except urllib.error.URLError as exc:
        raise CubeSandboxError("request failed: %s" % exc.reason) from exc


def _api_headers(config: ClusterConfig, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    headers = {"Accept": "application/json"}
    if config.api_key:
        headers["X-API-Key"] = config.api_key
    if extra:
        headers.update(extra)
    return headers


def _json_body(raw: bytes) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CubeSandboxError("invalid JSON from CubeAPI") from exc


def _as_config(
    config: Optional[ClusterConfig] = None,
    api_url: Optional[str] = None,
    proxy_url: Optional[str] = None,
    template_id: Optional[str] = None,
) -> ClusterConfig:
    if config is not None:
        return config
    return resolve_config(api_url=api_url, proxy_url=proxy_url, template_id=template_id)


def health(
    config: Optional[ClusterConfig] = None,
    api_url: Optional[str] = None,
) -> Dict[str, Any]:
    cfg = _as_config(config, api_url=api_url)
    status, _, raw = _request(cfg.api_url + "/health", headers=_api_headers(cfg), timeout=15)
    body = _json_body(raw) if raw else {}
    if status != 200:
        raise CubeSandboxError("health check failed with HTTP %s for %s" % (status, cfg.api_url))
    if not isinstance(body, dict):
        raise CubeSandboxError("health check returned a non-object body")
    result = dict(body)
    result["apiUrl"] = cfg.api_url
    return result


def _template_items(body: Any) -> List[Dict[str, Any]]:
    if isinstance(body, list):
        items = body
    elif isinstance(body, dict):
        items = body.get("templates") or body.get("data") or []
    else:
        raise CubeSandboxError("list templates returned an unexpected body")
    if not isinstance(items, list):
        raise CubeSandboxError("list templates returned an unexpected body")
    templates: List[Dict[str, Any]] = []
    for item in items:
        if isinstance(item, dict):
            templates.append(item)
    return templates


def list_templates(
    config: Optional[ClusterConfig] = None,
    api_url: Optional[str] = None,
) -> List[Dict[str, Any]]:
    cfg = _as_config(config, api_url=api_url)
    status, _, raw = _request(cfg.api_url + "/templates", headers=_api_headers(cfg), timeout=20)
    body = _json_body(raw) if raw else []
    if status != 200:
        raise CubeSandboxError("list templates failed with HTTP %s for %s" % (status, cfg.api_url))
    return _template_items(body)


def _template_id_of(item: Dict[str, Any]) -> str:
    value = item.get("templateID") or item.get("templateId") or item.get("id") or ""
    return str(value).strip()


def resolve_template_id(config: ClusterConfig) -> str:
    if config.template_id:
        return config.template_id
    ready = []
    for item in list_templates(config):
        status = str(item.get("status") or "").upper()
        template_id = _template_id_of(item)
        if status == "READY" and template_id:
            ready.append(template_id)
    if len(ready) == 1:
        return ready[0]
    if not ready:
        raise CubeSandboxError(
            "no READY template found at %s; set CUBE_TEMPLATE_ID or E2B_TEMPLATE_ID"
            % config.api_url
        )
    raise CubeSandboxError(
        "multiple READY templates found at %s; set CUBE_TEMPLATE_ID or E2B_TEMPLATE_ID"
        % config.api_url
    )


def list_sandboxes(config: Optional[ClusterConfig] = None) -> List[Dict[str, Any]]:
    cfg = _as_config(config)
    status, _, raw = _request(cfg.api_url + "/sandboxes", headers=_api_headers(cfg), timeout=20)
    body = _json_body(raw) if raw else []
    if status != 200:
        raise CubeSandboxError("list sandboxes failed with HTTP %s" % status)
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        items = body.get("sandboxes") or body.get("data") or []
        if isinstance(items, list):
            return items
    raise CubeSandboxError("list sandboxes returned an unexpected body")


def get_sandbox(sandbox_id: str, config: Optional[ClusterConfig] = None) -> Optional[Dict[str, Any]]:
    cfg = _as_config(config)
    status, _, raw = _request(
        cfg.api_url + "/sandboxes/" + sandbox_id,
        headers=_api_headers(cfg),
        timeout=20,
    )
    if status == 404:
        return None
    if status != 200:
        raise CubeSandboxError("get sandbox failed with HTTP %s" % status)
    body = _json_body(raw)
    if not isinstance(body, dict):
        raise CubeSandboxError("get sandbox returned a non-object body")
    return body


def create_sandbox(timeout_seconds: int = 60, config: Optional[ClusterConfig] = None) -> Dict[str, Any]:
    cfg = _as_config(config)
    template_id = resolve_template_id(cfg)
    payload = json.dumps({"templateID": template_id, "timeout": timeout_seconds}).encode("utf-8")
    status, _, raw = _request(
        cfg.api_url + "/sandboxes",
        method="POST",
        data=payload,
        headers=_api_headers(cfg, {"Content-Type": "application/json"}),
        timeout=90,
    )
    body = _json_body(raw) if raw else {}
    if status not in (200, 201) or not isinstance(body, dict) or not body.get("sandboxID"):
        raise CubeSandboxError("create sandbox failed with HTTP %s" % status)
    if not body.get("templateID"):
        body["templateID"] = template_id
    return body


def delete_sandbox(sandbox_id: str, config: Optional[ClusterConfig] = None) -> bool:
    cfg = _as_config(config)
    status, _, _ = _request(
        cfg.api_url + "/sandboxes/" + sandbox_id,
        method="DELETE",
        headers=_api_headers(cfg),
        timeout=30,
    )
    if status not in (200, 204, 404):
        raise CubeSandboxError("delete sandbox failed with HTTP %s" % status)
    return get_sandbox(sandbox_id, cfg) is None


def wait_until_running(
    sandbox_id: str,
    timeout: float = 60,
    config: Optional[ClusterConfig] = None,
) -> Dict[str, Any]:
    cfg = _as_config(config)
    deadline = time.time() + timeout
    last_state = None
    while time.time() < deadline:
        info = get_sandbox(sandbox_id, cfg)
        if info is None:
            raise CubeSandboxError("sandbox disappeared before it became running")
        last_state = info.get("state")
        if last_state == "running":
            return info
        time.sleep(0.5)
    raise CubeSandboxError("sandbox did not reach running state (last state: %s)" % last_state)


def _envd_headers(sandbox_id: str, access_token: Optional[str], extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    headers = {
        "E2b-Sandbox-Id": sandbox_id,
        "E2b-Sandbox-Port": ENVD_PORT,
    }
    if access_token:
        headers["X-Access-Token"] = access_token
    if extra:
        headers.update(extra)
    return headers


def wait_for_envd(
    sandbox_id: str,
    access_token: Optional[str],
    timeout: float = 30,
    config: Optional[ClusterConfig] = None,
) -> None:
    cfg = _as_config(config)
    deadline = time.time() + timeout
    last_status = None
    while time.time() < deadline:
        status, _, _ = _request(
            cfg.proxy_url + "/health",
            headers=_envd_headers(sandbox_id, access_token),
            timeout=10,
        )
        last_status = status
        if status in (200, 204):
            return
        time.sleep(0.4)
    raise CubeSandboxError("envd health check failed (last HTTP %s)" % last_status)


def _encode_connect_json(message: Dict[str, Any]) -> bytes:
    payload = json.dumps(message).encode("utf-8")
    return struct.pack(">BI", 0, len(payload)) + payload


def _decode_connect_stream(raw: bytes) -> List[Dict[str, Any]]:
    messages: List[Dict[str, Any]] = []
    offset = 0
    while offset + 5 <= len(raw):
        flags, length = struct.unpack(">BI", raw[offset : offset + 5])
        offset += 5
        chunk = raw[offset : offset + length]
        offset += length
        if len(chunk) != length:
            raise CubeSandboxError("truncated Connect stream from envd")
        if flags & 0x01:
            raise CubeSandboxError("compressed Connect frames are not supported")
        try:
            parsed = json.loads(chunk.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CubeSandboxError("invalid Connect JSON from envd") from exc
        if not isinstance(parsed, dict):
            raise CubeSandboxError("Connect frame was not a JSON object")
        if flags & 0x02:
            error = parsed.get("error")
            if error:
                raise CubeSandboxError("envd stream error: %s" % error)
            continue
        messages.append(parsed)
    if offset != len(raw):
        raise CubeSandboxError("trailing bytes in envd Connect stream")
    return messages


def _exit_code_from_end(end: Dict[str, Any]) -> Optional[int]:
    if "exitCode" in end and end["exitCode"] is not None:
        return int(end["exitCode"])
    status = str(end.get("status") or "")
    prefix = "exit status "
    if status.startswith(prefix):
        try:
            return int(status[len(prefix) :].split()[0])
        except ValueError:
            return None
    if end.get("exited") and not end.get("error"):
        return 0
    return None


def run_in_sandbox(
    sandbox_id: str,
    command: str,
    access_token: Optional[str] = None,
    timeout: float = 60,
    config: Optional[ClusterConfig] = None,
) -> Dict[str, Any]:
    cfg = _as_config(config)
    request = {
        "process": {
            "cmd": "/bin/bash",
            "args": ["-l", "-c", command],
        },
        "stdin": False,
    }
    timeout_ms = str(int(timeout * 1000))
    headers = _envd_headers(
        sandbox_id,
        access_token,
        {
            "Content-Type": "application/connect+json",
            "Connect-Protocol-Version": "1",
            "Connect-Timeout-Ms": timeout_ms,
            "Authorization": "Basic " + base64.b64encode(b"root:").decode("ascii"),
        },
    )
    status, _, raw = _request(
        cfg.proxy_url + "/process.Process/Start",
        method="POST",
        data=_encode_connect_json(request),
        headers=headers,
        timeout=timeout + 5,
    )
    if status != 200:
        raise CubeSandboxError("command start failed with HTTP %s" % status)

    stdout = bytearray()
    stderr = bytearray()
    exit_code: Optional[int] = None
    end_error = None
    for message in _decode_connect_stream(raw):
        event = message.get("event") or {}
        data = event.get("data") or {}
        if "stdout" in data:
            stdout.extend(base64.b64decode(data["stdout"]))
        if "stderr" in data:
            stderr.extend(base64.b64decode(data["stderr"]))
        if "end" in event:
            end = event["end"] or {}
            exit_code = _exit_code_from_end(end)
            end_error = end.get("error")

    if exit_code is None:
        raise CubeSandboxError("command ended without an exit code")
    result = {
        "stdout": stdout.decode("utf-8", errors="replace"),
        "stderr": stderr.decode("utf-8", errors="replace"),
        "exitCode": exit_code,
    }
    if end_error:
        result["error"] = str(end_error)
    return result


def run_command(
    command: Optional[str] = None,
    timeout: float = 60,
    config: Optional[ClusterConfig] = None,
    api_url: Optional[str] = None,
    proxy_url: Optional[str] = None,
    template_id: Optional[str] = None,
) -> Dict[str, Any]:
    cfg = _as_config(config, api_url=api_url, proxy_url=proxy_url, template_id=template_id)
    cmd = command or DEFAULT_COMMAND
    created = create_sandbox(config=cfg)
    sandbox_id = created["sandboxID"]
    access_token = created.get("envdAccessToken")
    deleted = False
    try:
        info = wait_until_running(sandbox_id, config=cfg)
        if not access_token:
            access_token = info.get("envdAccessToken")
        wait_for_envd(sandbox_id, access_token, config=cfg)
        result = run_in_sandbox(sandbox_id, cmd, access_token=access_token, timeout=timeout, config=cfg)
        result.update(
            {
                "ok": result["exitCode"] == 0,
                "command": cmd,
                "sandboxId": sandbox_id,
                "templateId": created.get("templateID") or resolve_template_id(cfg),
                "apiUrl": cfg.api_url,
                "proxyUrl": cfg.proxy_url,
            }
        )
        return result
    finally:
        deleted = delete_sandbox(sandbox_id, cfg)
        if not deleted:
            raise CubeSandboxError("sandbox %s was not deleted" % sandbox_id)

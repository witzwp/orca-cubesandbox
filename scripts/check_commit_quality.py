#!/usr/bin/env python3
"""Fail CI when the plugin manifest or committed files look unsafe."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from typing import Iterable, List, Sequence

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST_PATH = os.path.join(ROOT, "orca-plugin.json")

LIMA_MARKERS = ("23000", "127.0.0.1:23000")
SECRET_FILENAMES = {
    ".env",
    ".env.local",
    ".env.production",
    "credentials.json",
    "secrets.json",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
}
SECRET_SUFFIXES = (".pem", ".p12", ".pfx", ".key")
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".orca"}

HIGH_CONFIDENCE_SECRET = re.compile(
    r"("
    r"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"
    r"|AKIA[0-9A-Z]{16}"
    r"|ghp_[A-Za-z0-9]{20,}"
    r"|gho_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|e2b_[A-Za-z0-9]{16,}"
    r"|sk-[A-Za-z0-9]{20,}"
    r")"
)
ASSIGNED_SECRET = re.compile(
    r"""(?ix)
    (?:api[_-]?key|secret|token|password|passwd)
    \s*[:=]\s*
    ['"]([^'"]{12,})['"]
    """
)
PLACEHOLDER_VALUES = {
    "changeme",
    "placeholder",
    "example",
    "your-api-key",
    "your_api_key",
    "not-a-real-key",
}


def _fail(errors: Sequence[str]) -> int:
    for error in errors:
        sys.stderr.write(error + "\n")
    return 1


def _walk_manifest(value: object, path: str, errors: List[str]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = "%s.%s" % (path, key) if path else str(key)
            if str(key).lower() == "publisher":
                errors.append("orca-plugin.json must not include publisher (%s)" % child_path)
            lowered = str(key).lower()
            if any(part in lowered for part in ("secret", "password", "token", "apikey", "api_key")):
                if isinstance(child, str) and child.strip():
                    errors.append("orca-plugin.json contains a secret-like field at %s" % child_path)
            _walk_manifest(child, child_path, errors)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _walk_manifest(child, "%s[%d]" % (path, index), errors)
    elif isinstance(value, str):
        for marker in LIMA_MARKERS:
            if marker in value:
                errors.append(
                    "orca-plugin.json must not contain this Mac's Lima address marker %s" % marker
                )
                break
        if HIGH_CONFIDENCE_SECRET.search(value):
            errors.append("orca-plugin.json contains a value that looks like a secret at %s" % path)


def check_manifest() -> List[str]:
    errors: List[str] = []
    if not os.path.isfile(MANIFEST_PATH):
        return ["orca-plugin.json is missing"]
    try:
        with open(MANIFEST_PATH, encoding="utf-8") as handle:
            raw = handle.read()
        data = json.loads(raw)
    except ValueError as exc:
        return ["orca-plugin.json is not valid JSON: %s" % exc]
    if not isinstance(data, dict):
        return ["orca-plugin.json must be a JSON object"]
    if data.get("manifestVersion") != 2:
        errors.append("orca-plugin.json must have manifestVersion 2")
    license_value = data.get("license")
    if not isinstance(license_value, str) or not license_value.strip():
        errors.append("orca-plugin.json must include a license")
    if "publisher" in data:
        errors.append("orca-plugin.json must not include publisher")
    for marker in LIMA_MARKERS:
        if marker in raw:
            errors.append(
                "orca-plugin.json must not contain this Mac's Lima address marker %s" % marker
            )
    _walk_manifest(data, "", errors)
    # Deduplicate while keeping order.
    seen = set()
    unique: List[str] = []
    for error in errors:
        if error not in seen:
            seen.add(error)
            unique.append(error)
    return unique


def _git_files() -> List[str]:
    files: List[str] = []
    for args in (
        ["git", "ls-files", "-z"],
        ["git", "ls-files", "-z", "--others", "--exclude-standard"],
    ):
        try:
            output = subprocess.check_output(
                args,
                cwd=ROOT,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError):
            return []
        for item in output.split(b"\0"):
            if item:
                files.append(item.decode("utf-8"))
    # Preserve order while dropping duplicates.
    seen = set()
    unique: List[str] = []
    for path in files:
        if path not in seen:
            seen.add(path)
            unique.append(path)
    return unique


def _walk_files() -> List[str]:
    files: List[str] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [name for name in dirnames if name not in SKIP_DIRS]
        for name in filenames:
            full = os.path.join(dirpath, name)
            files.append(os.path.relpath(full, ROOT))
    return files


def _is_secret_filename(path: str) -> bool:
    name = os.path.basename(path)
    if name in SECRET_FILENAMES or name.startswith(".env."):
        return True
    lowered = name.lower()
    return lowered.endswith(SECRET_SUFFIXES)


def _looks_like_assigned_secret(text: str) -> Iterable[str]:
    for match in ASSIGNED_SECRET.finditer(text):
        value = match.group(1).strip()
        if value.lower() in PLACEHOLDER_VALUES:
            continue
        if value.startswith("${") or value.startswith("$"):
            continue
        yield value


def check_committed_secrets(paths: Sequence[str]) -> List[str]:
    errors: List[str] = []
    for rel in paths:
        if _is_secret_filename(rel):
            errors.append("committed secret-like file: %s" % rel)
            continue
        full = os.path.join(ROOT, rel)
        if not os.path.isfile(full):
            continue
        try:
            with open(full, "rb") as handle:
                raw = handle.read()
        except OSError as exc:
            errors.append("could not read %s: %s" % (rel, exc))
            continue
        if b"\0" in raw:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if HIGH_CONFIDENCE_SECRET.search(text):
            errors.append("committed file looks like it contains a secret: %s" % rel)
            continue
        if rel == "orca-plugin.json":
            continue
        for _value in _looks_like_assigned_secret(text):
            errors.append("committed file looks like it assigns a secret: %s" % rel)
            break
    return errors


def main() -> int:
    errors = check_manifest()
    tracked = _git_files()
    paths = tracked or _walk_files()
    errors.extend(check_committed_secrets(paths))
    if errors:
        return _fail(errors)
    sys.stdout.write("manifest and secret checks passed\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

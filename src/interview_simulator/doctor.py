from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

from .config import Settings
from .files import private_directory, reject_links
from .speech import Speech

_FINGERPRINT_CACHE: dict[tuple[str, int, int], str] = {}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _fingerprint_store_path(settings: Settings) -> Path:
    return settings.state_root / "model-fingerprints.json"


def _load_fingerprint_store(path: Path) -> dict[str, dict[str, object]]:
    try:
        if not path.is_file():
            return {}
        reject_links(path)
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_fingerprint_store(path: Path, data: dict[str, dict[str, object]]) -> None:
    try:
        private_directory(path.parent)
        reject_links(path)
        temp = path.with_name(path.name + ".tmp")
        reject_links(temp)
        temp.write_text(json.dumps(data, sort_keys=True, indent=2), encoding="utf-8")
        if os.name != "nt":
            temp.chmod(0o600)
        os.replace(temp, path)
    except (OSError, ValueError):
        pass


def _model_sha256(settings: Settings, model: Path, *, verify_hash: bool = False) -> tuple[str | None, bool]:
    resolved = str(model.resolve())
    stat = model.stat()
    key = (resolved, stat.st_size, stat.st_mtime_ns)
    if not verify_hash:
        cached = _FINGERPRINT_CACHE.get(key)
        if cached:
            return cached, True
        store_path = _fingerprint_store_path(settings)
        stored = _load_fingerprint_store(store_path).get(resolved)
        if isinstance(stored, dict):
            stored_sha = stored.get("sha256")
            if (
                stored.get("bytes") == stat.st_size
                and stored.get("mtime_ns") == stat.st_mtime_ns
                and isinstance(stored_sha, str)
                and _SHA256_RE.match(stored_sha)
            ):
                _FINGERPRINT_CACHE[key] = stored_sha
                return stored_sha, True
        return None, False

    digest = hashlib.sha256()
    with model.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    hex_digest = digest.hexdigest()
    _FINGERPRINT_CACHE[key] = hex_digest
    store_path = _fingerprint_store_path(settings)
    records = _load_fingerprint_store(store_path)
    records[resolved] = {"bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns, "sha256": hex_digest}
    _save_fingerprint_store(store_path, records)
    return hex_digest, False


def diagnostics(settings: Settings, *, verify_hash: bool = False) -> dict[str, object]:
    model = settings.model_path
    model_info: dict[str, object] = {"configured": bool(model), "exists": bool(model and model.is_file())}
    if model and model.is_file():
        sha256, cached = _model_sha256(settings, model, verify_hash=verify_hash)
        model_info.update(
            {
                "name": model.name,
                "bytes": model.stat().st_size,
                "sha256": sha256,
                "sha256_cached": cached,
            }
        )
    endpoint_ok = False
    try:

        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        with build_opener(ProxyHandler({}), NoRedirect()).open(
            settings.model_url.removesuffix("/v1") + "/health", timeout=2
        ) as response:
            endpoint_ok = response.status == 200
    except (OSError, URLError):
        pass
    return {
        "python": sys.version.split()[0],
        "os": platform.system(),
        "architecture": platform.machine(),
        "llama_server": bool(shutil.which("llama-server")),
        "model": model_info,
        "model_endpoint": settings.model_url,
        "endpoint_healthy": endpoint_ok,
        "speech": Speech().capabilities(),
        "primary_profile": "Qwen3.5-9B Q4_K_M",
        "fallback_profile": "Qwen3.5-4B Q4_K_M",
    }

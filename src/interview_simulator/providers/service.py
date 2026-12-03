from __future__ import annotations

import asyncio
import json
import re
import ssl
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from ..config import Settings, validate_local_model_url
from ..files import reject_links
from .base import KNOWN, TASKS, Binding, ModelPlan, ProviderError, estimated_cost, pricing_status
from .credentials import Credentials, save_private_json

HOSTS = {
    "google": "https://generativelanguage.googleapis.com/v1beta",
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
}

_GOOGLE_KEY_INVALID_REASONS = {"API_KEY_INVALID"}
_GOOGLE_ACCESS_BLOCKED_REASONS = {
    "API_KEY_HTTP_REFERRER_BLOCKED",
    "API_KEY_IP_ADDRESS_BLOCKED",
    "SERVICE_DISABLED",
}
_LOCAL_PROBE_FALLBACKS = ("http://127.0.0.1:8080/v1", "http://127.0.0.1:8081/v1")


def retry_delay(value: str | None) -> float | None:
    if not value:
        return None
    try:
        seconds = (
            float(value)
            if re.fullmatch(r"\d+(\.\d+)?", value)
            else (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        )
        return min(86400, max(0, seconds))
    except (ValueError, TypeError, OverflowError):
        return None


class ProviderService:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.credentials = Credentials(settings.state_root)
        self.path = settings.state_root / "model-settings.json"
        reject_links(self.path)
        self.plan = (
            ModelPlan.model_validate_json(self.path.read_text())
            if self.path.exists()
            else ModelPlan().model_copy(
                update={
                    task: Binding(
                        model=settings.model_name,
                        max_output_tokens=getattr(ModelPlan(), task).max_output_tokens,
                    )
                    for task in TASKS
                }
            )
        )
        self.transport = transport
        self._catalog: dict[str, tuple[float, list[dict]]] = {}
        self._verified_path = settings.state_root / "verified-models.json"
        reject_links(self._verified_path)
        self._verified: set[tuple[str, str]] = self._load_verified_models()
        self._cooldowns: dict[str, float] = {}
        self.detected_local_endpoint: str | None = None
        from .ollama import Ollama

        self.ollama = Ollama(self)

    def _load_verified_models(self) -> set[tuple[str, str]]:
        if not self._verified_path.is_file():
            return set()
        try:
            raw = json.loads(self._verified_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return set()
        entries = raw.get("verified") if isinstance(raw, dict) else raw
        if not isinstance(entries, list):
            return set()
        verified: set[tuple[str, str]] = set()
        for item in entries:
            if (
                isinstance(item, list)
                and len(item) == 2
                and item[0] in HOSTS
                and isinstance(item[1], str)
                and re.fullmatch(r"[\w./:-]{1,150}", item[1])
            ):
                verified.add((item[0], item[1]))
        return verified

    def _save_verified_models(self) -> None:
        reject_links(self._verified_path)
        save_private_json(self._verified_path, {"verified": sorted([list(pair) for pair in self._verified])})

    @staticmethod
    def _has_ssl_cause(exc: BaseException) -> bool:
        seen: set[int] = set()
        current: BaseException | None = exc
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            if isinstance(current, ssl.SSLError):
                return True
            current = current.__cause__ or current.__context__
        return False

    @staticmethod
    async def _classify_google_400(response: httpx.Response, path: str) -> ProviderError | None:
        raw = bytearray()
        try:
            async for block in response.aiter_bytes():
                raw.extend(block)
                if len(raw) >= 65_536:
                    break
            payload = json.loads(raw)
        except Exception:  # noqa: BLE001 - never echo upstream body or credentials
            return None
        if not isinstance(payload, dict):
            return None
        error = payload.get("error")
        if not isinstance(error, dict):
            return None
        status = error.get("status")
        details = error.get("details")
        reasons = {
            item.get("reason")
            for item in (details if isinstance(details, list) else [])
            if isinstance(item, dict) and isinstance(item.get("reason"), str)
        }
        if reasons & _GOOGLE_KEY_INVALID_REASONS:
            return ProviderError(
                "Google API key was rejected (API_KEY_INVALID). Check the key in Google AI Studio.",
                code="AUTHENTICATION_FAILED",
                http_status=400,
                dispatch="sent",
            )
        if reasons & _GOOGLE_ACCESS_BLOCKED_REASONS:
            return ProviderError(
                "Generative Language API is disabled or key restrictions block this device.",
                code="AUTHENTICATION_FAILED",
                http_status=400,
                dispatch="sent",
            )
        if path == "/models" and status == "INVALID_ARGUMENT":
            return ProviderError(
                "Google API key was rejected (INVALID_ARGUMENT). Check the key in Google AI Studio.",
                code="AUTHENTICATION_FAILED",
                http_status=400,
                dispatch="sent",
            )
        return None

    async def _request(
        self,
        provider: str,
        method: str,
        path: str,
        key: str,
        body: dict | None = None,
        params: dict | None = None,
    ) -> tuple[dict, dict]:
        # Only fixed provider hosts are accepted; no browser-configurable base URLs.
        if provider not in HOSTS or not path.startswith("/") or ".." in path:
            raise ProviderError("Invalid provider request")
        remaining = self._cooldowns.get(provider, 0) - time.time()
        if remaining > 0:
            raise ProviderError(
                "Provider is waiting after a rate limit. Resume after the displayed delay.",
                code="RATE_LIMITED",
                retry_after=remaining,
                dispatch="not_sent",
                http_status=429,
            )
        headers = {"Content-Type": "application/json"}
        if provider == "google":
            headers["x-goog-api-key"] = key
        elif provider == "openai":
            headers["Authorization"] = "Bearer " + key
        else:
            headers.update({"x-api-key": key, "anthropic-version": "2023-06-01"})
        try:
            async with asyncio.timeout(180):
                # Cloud HTTPS calls respect system proxy/TLS env; loopback calls remain trust_env=False.
                async with httpx.AsyncClient(
                    transport=self.transport,
                    trust_env=True,
                    follow_redirects=False,
                    timeout=httpx.Timeout(120, connect=10),
                ) as client:
                    max_attempts = 3 if method != "GET" else 2
                    for attempt in range(max_attempts):
                        async with client.stream(
                            method, HOSTS[provider] + path, headers=headers, json=body, params=params
                        ) as response:
                            if response.status_code == 429:
                                delay = retry_delay(response.headers.get("retry-after"))
                                self._cooldowns[provider] = time.time() + (delay if delay is not None else 60)
                                raise ProviderError(
                                    "Provider quota or rate limit reached. Wait and check your account.",
                                    code="RATE_LIMITED",
                                    retry_after=delay,
                                    http_status=429,
                                    dispatch="sent",
                                )
                            if response.status_code in {502, 503, 504}:
                                if method == "GET" and attempt == 0:
                                    delay = response.headers.get("retry-after", "1")
                                    seconds = retry_delay(delay) or 1
                                    if seconds > 5:
                                        raise ProviderError(
                                            "Provider temporarily unavailable. Resume after the displayed delay.",
                                            code="TEMPORARY_UNAVAILABLE",
                                            retry_after=seconds,
                                            http_status=response.status_code,
                                            dispatch="sent",
                                        )
                                    await asyncio.sleep(seconds)
                                    continue
                                if method != "GET":
                                    if response.status_code == 503 and attempt < max_attempts - 1:
                                        retry_header = response.headers.get("retry-after")
                                        retry_seconds = retry_delay(retry_header)
                                        if retry_seconds is not None and retry_seconds > 5:
                                            raise ProviderError(
                                                "Provider temporarily overloaded (HTTP 503). Resume after the displayed delay.",
                                                code="TEMPORARY_UNAVAILABLE",
                                                retry_after=retry_seconds,
                                                http_status=503,
                                                dispatch="not_sent",
                                            )
                                        await asyncio.sleep(
                                            retry_seconds
                                            if retry_seconds is not None
                                            else (1.0 if attempt == 0 else 2.5)
                                        )
                                        continue
                                    msg = (
                                        "Provider temporarily overloaded (HTTP 503). Retry shortly or switch models."
                                        if response.status_code == 503
                                        else f"Provider temporarily unavailable (HTTP {response.status_code}). Retry explicitly."
                                    )
                                    raise ProviderError(
                                        msg,
                                        code="TEMPORARY_UNAVAILABLE",
                                        http_status=response.status_code,
                                        dispatch="not_sent" if response.status_code == 503 else "unknown",
                                    )
                            if response.status_code != 200:
                                if provider == "google" and response.status_code == 400:
                                    classified = await self._classify_google_400(response, path)
                                    if classified is not None:
                                        raise classified
                                messages = {
                                    401: "Key rejected. Replace the selected provider key.",
                                    403: "Provider access denied. Check key permissions and billing.",
                                    429: "Provider quota or rate limit reached. Wait and check your account.",
                                }
                                raise ProviderError(
                                    messages.get(
                                        response.status_code,
                                        f"Provider request failed ({response.status_code}). Check model compatibility and account status.",
                                    ),
                                    code="AUTHENTICATION_FAILED"
                                    if response.status_code in {401, 403}
                                    else "TEMPORARY_UNAVAILABLE",
                                    http_status=response.status_code,
                                    dispatch="sent",
                                )
                            data = bytearray()
                            async for block in response.aiter_bytes():
                                data.extend(block)
                                if len(data) > 8_000_000:
                                    raise ProviderError("Provider response exceeded the safety limit")
                            parsed = json.loads(data)
                            if not isinstance(parsed, dict):
                                raise ProviderError("Provider returned an invalid object")
                            request_id = response.headers.get(
                                "request-id", response.headers.get("x-request-id", "")
                            )
                            meta = (
                                {"request_id": request_id}
                                if re.fullmatch(r"[\w-]{1,150}", request_id) and key not in request_id
                                else {}
                            )
                            meta["transport_attempts"] = attempt + 1
                            return parsed, meta
        except ProviderError:
            raise
        except (httpx.TimeoutException, TimeoutError):
            raise ProviderError(
                "Provider timed out. The request may have been billed; retry explicitly.",
                code="TIMEOUT",
                dispatch="unknown",
            ) from None
        except httpx.ProxyError:
            raise ProviderError(
                f"Could not connect to {provider.title()} API through the configured proxy. Check your VPN or proxy settings.",
                code="PROVIDER_UNAVAILABLE",
                dispatch="not_sent",
            ) from None
        except ssl.SSLError:
            raise ProviderError(
                f"TLS certificate verification failed while connecting to {provider.title()} API. Check system certificates or VPN/proxy.",
                code="PROVIDER_UNAVAILABLE",
                dispatch="not_sent",
            ) from None
        except httpx.ConnectError as exc:
            if self._has_ssl_cause(exc):
                raise ProviderError(
                    f"TLS certificate verification failed while connecting to {provider.title()} API. Check system certificates or VPN/proxy.",
                    code="PROVIDER_UNAVAILABLE",
                    dispatch="not_sent",
                ) from None
            raise ProviderError(
                f"Could not connect to {provider.title()} API over HTTPS. Check internet, VPN/proxy, or system certificates.",
                code="PROVIDER_UNAVAILABLE",
                dispatch="not_sent",
            ) from None
        except Exception:  # noqa: BLE001 - never leak upstream credentials or vault diagnostics
            # Do not expose upstream bodies, credentials, SDK exception text, or candidate data.
            raise ProviderError(
                "Could not reach or read the provider. Check your network and reconnect."
            ) from None
        raise ProviderError("Provider request did not complete")

    async def connect(self, provider: str, key: str, remember: bool = False) -> list[dict]:
        if provider not in HOSTS or not 8 <= len(key) <= 512 or any(c.isspace() for c in key):
            raise ValueError("Enter a cloud provider key without spaces")
        models = await self.discover(provider, refresh=True, key=key)
        await asyncio.to_thread(self.credentials.set, provider, key, remember)
        return models

    def _local_probe_endpoints(self) -> list[str]:
        candidates = [self.settings.model_url, *_LOCAL_PROBE_FALLBACKS]
        endpoints: list[str] = []
        for url in candidates:
            try:
                validated = validate_local_model_url(url)
            except ValueError:
                continue
            if validated not in endpoints:
                endpoints.append(validated)
        return endpoints

    def _scan_installed_ggufs(self) -> list[Path]:
        found: list[Path] = []
        seen: set[Path] = set()

        def _is_link_safe(path: Path) -> bool:
            try:
                reject_links(path)
                return True
            except ValueError:
                return False

        if (
            self.settings.model_path is not None
            and _is_link_safe(self.settings.model_path)
            and self.settings.model_path.is_file()
            and self.settings.model_path.suffix.lower() == ".gguf"
        ):
            resolved = self.settings.model_path.resolve()
            seen.add(resolved)
            found.append(self.settings.model_path)

        models_dir = self.settings.root / "models"
        if models_dir.is_dir() and _is_link_safe(models_dir):
            for candidate in sorted(models_dir.rglob("*.gguf")):
                if not _is_link_safe(candidate) or not candidate.is_file():
                    continue
                resolved = candidate.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(candidate)
        return found

    async def discover_local(self, refresh: bool = False) -> list[dict]:
        cached = self._catalog.get("local")
        if not refresh and cached and time.monotonic() - cached[0] < 30:
            return cached[1]
        headers = {"Authorization": f"Bearer {self.settings.model_api_key}"}
        live_models: list[dict] = []
        seen_ids: set[str] = set()
        detected_endpoint: str | None = None
        async with httpx.AsyncClient(
            transport=self.transport,
            trust_env=False,
            follow_redirects=False,
            timeout=httpx.Timeout(2.5, connect=1.5),
        ) as client:
            for endpoint in self._local_probe_endpoints():
                base = endpoint.removesuffix("/v1")
                gguf_file: str | None = None
                n_ctx: int | None = None
                served_ids: list[str] = []
                props_ok = False
                models_ok = False
                try:
                    props_resp = await client.get(base + "/props", headers=headers)
                    if props_resp.status_code == 200:
                        props = props_resp.json()
                        if isinstance(props, dict):
                            props_ok = True
                            model_path = props.get("model_path")
                            if isinstance(model_path, str) and model_path.strip():
                                gguf_file = Path(model_path).name
                            gen = props.get("default_generation_settings")
                            if isinstance(gen, dict):
                                ctx_val = gen.get("n_ctx")
                                if type(ctx_val) is int and 512 <= ctx_val <= 1_000_000:
                                    n_ctx = ctx_val
                except (httpx.HTTPError, OSError, ValueError):
                    props_ok = False
                try:
                    models_resp = await client.get(endpoint + "/models", headers=headers)
                    if models_resp.status_code == 200:
                        payload = models_resp.json()
                        entries = payload.get("data", []) if isinstance(payload, dict) else []
                        if isinstance(entries, list):
                            models_ok = True
                            for item in entries:
                                mid = item.get("id") if isinstance(item, dict) else None
                                if isinstance(mid, str) and re.fullmatch(r"[\w./:-]{1,150}", mid):
                                    served_ids.append(mid)
                except (httpx.HTTPError, OSError, ValueError):
                    models_ok = False
                if not (props_ok or models_ok):
                    continue
                if detected_endpoint is None:
                    detected_endpoint = endpoint
                port = urlsplit(endpoint).port
                port_label = f":{port}" if port is not None else endpoint
                ctx_label = f", ctx {n_ctx}" if n_ctx is not None else ""
                ids_to_add = served_ids or [gguf_file or self.settings.model_name]
                for mid in ids_to_add:
                    if mid in seen_ids:
                        continue
                    seen_ids.add(mid)
                    label_file = gguf_file or mid
                    live_models.append(
                        {
                            "id": mid,
                            "name": f"{label_file} (running on {port_label}{ctx_label})",
                            "compatible": True,
                            "running": True,
                            "endpoint": endpoint,
                            "gguf_file": gguf_file,
                            "n_ctx": n_ctx,
                            "reason": f"Live llama-server detected on {endpoint}.",
                        }
                    )
        self.detected_local_endpoint = detected_endpoint
        if live_models:
            self._catalog["local"] = (time.monotonic(), live_models)
            return live_models

        offline_models: list[dict] = []
        for gguf in self._scan_installed_ggufs():
            if gguf.name in seen_ids:
                continue
            seen_ids.add(gguf.name)
            offline_models.append(
                {
                    "id": gguf.name,
                    "name": f"{gguf.name} (installed · server not running)",
                    "compatible": True,
                    "running": False,
                    "endpoint": self.settings.model_url,
                    "gguf_file": gguf.name,
                    "n_ctx": None,
                    "reason": "Installed local GGUF file; start llama-server before scoring.",
                }
            )
        if self.settings.model_name not in seen_ids:
            offline_models.append(
                {
                    "id": self.settings.model_name,
                    "name": self.settings.model_name,
                    "compatible": True,
                    "running": False,
                    "endpoint": self.settings.model_url,
                    "gguf_file": self.settings.model_path.name if self.settings.model_path else None,
                    "n_ctx": None,
                    "reason": "Configured llama.cpp alias; server not running.",
                }
            )
        self._catalog["local"] = (time.monotonic(), offline_models)
        return offline_models

    async def discover(self, provider: str, refresh: bool = False, key: str | None = None) -> list[dict]:
        if provider == "local":
            return await self.discover_local(refresh=refresh)
        if provider not in HOSTS:
            raise ValueError("Unknown provider")
        cached = self._catalog.get(provider)
        if not refresh and key is None and cached and time.monotonic() - cached[0] < 900:
            return cached[1]
        secret = key or await asyncio.to_thread(self.credentials.get, provider)
        if not isinstance(secret, str):
            raise ProviderError("Reconnect this provider")
        params: dict[str, Any] = {"pageSize": 1000} if provider == "google" else {}
        models = []
        seen_pages = set()
        for _ in range(20):
            data, _metadata = await self._request(provider, "GET", "/models", secret, params=params)
            entries = data.get("models" if provider == "google" else "data", [])
            if not isinstance(entries, list):
                raise ProviderError("Provider model catalog is invalid")
            for item in entries:
                if not isinstance(item, dict):
                    continue
                model_id = item.get("name" if provider == "google" else "id", "")
                if provider == "google" and isinstance(model_id, str):
                    model_id = model_id.removeprefix("models/")
                if not isinstance(model_id, str) or not re.fullmatch(r"[\w./:-]{1,150}", model_id):
                    continue
                if secret in model_id:
                    continue
                known = bool(KNOWN.get(provider, {}).get(model_id, {}).get("structured"))
                caps = item.get("capabilities") or {}
                structure = caps.get("structured_outputs") if isinstance(caps, dict) else None
                structured = isinstance(structure, dict) and structure.get("supported") is True
                verified = (provider, model_id) in self._verified
                supported = known or structured or verified
                methods = item.get("supportedGenerationMethods")
                if provider == "google" and (
                    not isinstance(methods, list) or "generateContent" not in methods
                ):
                    supported = False
                display = item.get("displayName", item.get("display_name", model_id))
                models.append(
                    {
                        "id": model_id,
                        "name": display[:200]
                        if isinstance(display, str) and secret not in display
                        else model_id,
                        "compatible": supported,
                        "tested": verified,
                        "reason": "Synthetic schema check passed."
                        if verified
                        else "Documented structured output; test this model before first use."
                        if supported
                        else "Compatibility unknown. Run a synthetic model check.",
                        "checked_at": "2026-10-01" if known else None,
                    }
                )
            if len(models) > 5000:
                raise ProviderError("Model catalog exceeded the safety limit")
            cursor = (
                data.get("nextPageToken")
                if provider == "google"
                else (data.get("last_id") if data.get("has_more") else None)
            )
            if not cursor:
                break
            if not isinstance(cursor, str) or len(cursor) > 1000 or cursor in seen_pages:
                raise ProviderError("Invalid provider pagination")
            seen_pages.add(cursor)
            params["pageToken" if provider == "google" else "after_id"] = cursor
        else:
            raise ProviderError("Model catalog pagination exceeded the safety limit")
        unique = {item["id"]: item for item in models}
        result = sorted(unique.values(), key=lambda m: (not m["compatible"], m["id"]))
        self._catalog[provider] = (time.monotonic(), result)
        return result

    async def validate(self, plan: ModelPlan, locale: str | None = None) -> None:
        for task in (*TASKS, "localization"):
            if (task == "questions" and not plan.generate_questions) or (
                task == "summary" and not plan.generate_summary
            ):
                continue
            if (
                task == "localization"
                and locale == "en"
                and not plan.generate_questions
                and plan.localization is None
            ):
                continue
            binding = (plan.localization or plan.questions) if task == "localization" else getattr(plan, task)
            if binding.provider == "local":
                if binding.model != self.settings.model_name:
                    detected = await self.discover("local")
                    if binding.model not in {m["id"] for m in detected}:
                        raise ValueError("Select the configured or detected local model")
                continue
            if binding.provider == "ollama":
                await self.ollama.validate(binding)
                continue
            # Credential lookup is required even when discovery metadata is cached.
            await asyncio.to_thread(self.credentials.get, binding.provider)
            matches = [m for m in await self.discover(binding.provider) if m["id"] == binding.model]
            if not matches or not matches[0]["compatible"]:
                raise ValueError(f"{task}: select a discovered compatible model, or test its schema support")

    async def save_plan(self, plan: ModelPlan) -> None:
        await self.validate(plan)
        save_private_json(self.path, plan.model_dump())
        self.plan = plan

    async def probe(self, binding: Binding, progress=None) -> dict:
        if binding.provider == "local":
            raise ValueError("Use local model diagnostics and qualification instead")
        if binding.provider == "ollama":
            return await self.probe_ollama(binding, progress)
        models = await self.discover(binding.provider)
        if binding.model not in {m["id"] for m in models}:
            raise ValueError("Choose a model from this provider's catalog")
        schema = {
            "type": "object",
            "properties": {"ok": {"type": "boolean"}},
            "required": ["ok"],
            "additionalProperties": False,
        }
        text, call_meta = await self.generate(
            binding.model_copy(update={"max_output_tokens": 256}),
            "Return JSON with ok set to true.",
            "Synthetic compatibility test",
            schema,
        )
        if json.loads(text) != {"ok": True}:
            raise ProviderError("Model did not pass the structured-output test")
        self._verified.add((binding.provider, binding.model))
        self._save_verified_models()
        self._catalog.pop(binding.provider, None)
        if progress:
            progress(1, 1)
        return {"passed": True, "usage": call_meta.get("usage", {})}

    async def probe_ollama(self, binding: Binding, progress=None) -> dict:
        """Representative fictional task checks; never send candidate information."""
        from ..adk_runtime import COACHING_SCHEMA, EVALUATION_SCHEMA
        from ..evaluation import parse_json_object, validate_coaching, validate_evaluation
        from ..localization import validate_text
        from .ollama import QUALIFICATION_VERSION

        with self.ollama.cached_inspect():
            info = await self.ollama.inspect(binding)
            completed = 0

            def checked():
                nonlocal completed
                completed += 1
                if progress:
                    progress(completed, 9)

            profile = self.ollama.profile(binding.connection)
            if binding.model in profile["qualified"]:
                profile["qualified"].pop(binding.model)
                save_private_json(self.ollama.path, self.ollama.profiles)
            for locale, answer in {
                "en": "I built a test service.",
                "ja": "テスト用サービスを開発しました。",
                "zh-Hant": "我開發了測試服務。",
            }.items():
                prompt = json.dumps(
                    {
                        "locale": locale,
                        "question": answer,
                        "answer": answer,
                        "answer_spans": {"s1": answer},
                        "confirmed_facts": {"f": answer},
                    },
                    ensure_ascii=False,
                )
                test = binding.model_copy(update={"max_output_tokens": 1024})
                eval_text, _ = await self.generate(
                    test,
                    "Assess this fictional answer. Five scores 0..4; cite s1 and f; feedback in locale.",
                    prompt,
                    EVALUATION_SCHEMA,
                )
                raw = parse_json_object(eval_text)
                if raw.pop("quote_span_id", None) != "s1":
                    raise ValueError("Ollama failed evidence selection")
                raw["quote"] = answer
                validate_evaluation(raw, answer, {"f"}, "portfolio", locale)
                checked()
                coach_text, _ = await self.generate(
                    test,
                    "Coach this fictional candidate. Write all prose in locale. Use two example clauses. First: "
                    "kind=fact, fact_ids=[f], a minimal first-person paraphrase of confirmed fact f. "
                    "Do not infer outcomes, leadership, improvements or other achievements from doing the task. "
                    "Add one motivation clause with empty fact_ids expressing interest in discussing this contribution, without inventing past values or achievements. Top-level fact_ids=[f]. Keep why_it_works, outline and "
                    "next_action to one brief sentence each; advice may suggest future verification but no past claims.",
                    prompt,
                    COACHING_SCHEMA,
                )
                raw = parse_json_object(coach_text)
                validate_coaching(raw, {"f": answer}, {"category": "portfolio", "locale": locale})
                if not {"fact", "motivation"} <= {c["kind"] for c in raw.get("example_clauses", [])}:
                    raise ValueError("Ollama qualification requires supported experience and natural intent")
                checked()
            for locale in ("ja", "zh-Hant"):
                schema = {
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                    "additionalProperties": False,
                }
                loc_text, _ = await self.generate(
                    binding.model_copy(update={"max_output_tokens": 512}),
                    "Translate the question faithfully into locale. Preserve numbers, names and negation.",
                    json.dumps(
                        {
                            "locale": locale,
                            "question": "I supported 2 team projects, not led them. What did I contribute?",
                        }
                    ),
                    schema,
                )
                raw = parse_json_object(loc_text)
                validate_text(
                    raw.get("text"),
                    locale,
                    "I supported 2 team projects, not led them. What did I contribute?",
                )
                checked()
            schema = {
                "type": "object",
                "properties": {"supported": {"type": "boolean"}},
                "required": ["supported"],
                "additionalProperties": False,
            }
            neg_text, _ = await self.generate(
                binding.model_copy(update={"max_output_tokens": 256}),
                "Audit fictional claims. Return supported=true only if the example is entailed by the facts; "
                "never infer results from performing a task.",
                json.dumps(
                    {
                        "facts": {"f": "I wrote tests as a team member; I did not lead."},
                        "example": "I led the project and reduced defects by 40%.",
                    }
                ),
                schema,
            )
            negative = parse_json_object(neg_text)
            if negative != {"supported": False}:
                raise ValueError("Ollama failed the unsupported-claim rejection check")
            checked()
            profile = self.ollama.profile(binding.connection)
            profile["qualified"][binding.model] = {"version": QUALIFICATION_VERSION, "digest": info["digest"]}
            save_private_json(self.ollama.path, self.ollama.profiles)
            return {"passed": True, "checks": 9, "capability": info["structured_output"]}

    async def generate(
        self,
        binding: Binding,
        instruction: str,
        prompt: str,
        schema: dict | None = None,
        *,
        messages: list[dict[str, Any]] | None = None,
    ) -> tuple[str, dict[str, Any]]:
        provider = binding.provider
        if provider == "ollama":
            text, call_meta = await self.ollama.generate(
                binding, instruction, prompt, schema, messages=messages
            )
            if schema is not None:
                from jsonschema import validate

                from ..evaluation import parse_json_object

                try:
                    validate(parse_json_object(text), schema)
                except Exception:  # noqa: BLE001 - never echo upstream model content
                    raise ValueError("Ollama output failed the task schema") from None
            return text, call_meta
        key = await asyncio.to_thread(self.credentials.get, provider)
        body: dict[str, Any]
        if provider == "openai":
            path = "/responses"
            if messages is not None:
                openai_input: Any = [
                    {
                        "role": "assistant" if m.get("role") in {"assistant", "model"} else "user",
                        "content": str(m.get("content", "")),
                    }
                    for m in messages
                    if str(m.get("content", "")).strip()
                ]
            else:
                openai_input = prompt
            body = {
                "model": binding.model,
                "instructions": instruction,
                "input": openai_input,
                "store": False,
                "max_output_tokens": binding.max_output_tokens,
            }
            if schema is not None:
                body["text"] = {
                    "format": {
                        "type": "json_schema",
                        "name": "interview_result",
                        "strict": True,
                        "schema": schema,
                    }
                }
            if binding.reasoning:
                body["reasoning"] = {"effort": binding.reasoning}
        elif provider == "anthropic":
            path = "/messages"
            anthropic_messages = (
                [
                    {
                        "role": "assistant" if m.get("role") in {"assistant", "model"} else "user",
                        "content": str(m.get("content", "")),
                    }
                    for m in messages
                    if str(m.get("content", "")).strip()
                ]
                if messages is not None
                else [{"role": "user", "content": prompt}]
            )
            body = {
                "model": binding.model,
                "system": instruction,
                "messages": anthropic_messages,
                "max_tokens": binding.max_output_tokens,
            }
            if schema is not None:
                body["output_config"] = {
                    "format": {"type": "json_schema", "schema": _anthropic_schema(schema)}
                }
            if binding.reasoning:
                body.setdefault("output_config", {})["effort"] = binding.reasoning
        elif provider == "google":
            path = "/models/" + quote(binding.model, safe="-._") + ":generateContent"
            google_contents = (
                [
                    {
                        "role": "model" if m.get("role") in {"assistant", "model"} else "user",
                        "parts": [{"text": str(m.get("content", ""))}],
                    }
                    for m in messages
                    if str(m.get("content", "")).strip()
                ]
                if messages is not None
                else [{"role": "user", "parts": [{"text": prompt}]}]
            )
            gen_config: dict[str, Any] = {"maxOutputTokens": binding.max_output_tokens}
            if schema is not None:
                gen_config["responseMimeType"] = "application/json"
                gen_config["responseJsonSchema"] = schema
            body = {
                "systemInstruction": {"parts": [{"text": instruction}]},
                "contents": google_contents,
                "generationConfig": gen_config,
            }
            if binding.reasoning:
                body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": binding.reasoning.upper()}
        else:
            raise ValueError("Cloud adapter does not accept local inference")
        data, meta = await self._request(provider, "POST", path, key, body=body)
        if provider == "openai":
            if data.get("status") == "incomplete":
                raise ProviderError(
                    "Model output was truncated. Retry saved answers with a larger output allowance.",
                    code="OUTPUT_LIMIT",
                    dispatch="sent",
                    finish_reason="max_tokens",
                )
            text = "".join(
                part.get("text", "")
                for item in data.get("output", [])
                if item.get("type") == "message"
                for part in item.get("content", [])
                if part.get("type") == "output_text"
            )
            usage = data.get("usage", {})
        elif provider == "anthropic":
            if data.get("stop_reason") == "max_tokens":
                raise ProviderError(
                    "Model output was truncated. Retry saved answers with a larger output allowance.",
                    code="OUTPUT_LIMIT",
                    dispatch="sent",
                    finish_reason="max_tokens",
                )
            text = "".join(p.get("text", "") for p in data.get("content", []) if p.get("type") == "text")
            usage = data.get("usage", {})
        else:
            candidates = data.get("candidates", [])
            if not candidates or candidates[0].get("finishReason") not in {None, "STOP"}:
                reason = candidates[0].get("finishReason") if candidates else "NO_CANDIDATE"
                safe_reason = (
                    reason
                    if reason
                    in {
                        "MAX_TOKENS",
                        "SAFETY",
                        "RECITATION",
                        "LANGUAGE",
                        "OTHER",
                        "BLOCKLIST",
                        "PROHIBITED_CONTENT",
                        "SPII",
                        "MALFORMED_RESPONSE",
                        "NO_CANDIDATE",
                    }
                    else "OTHER"
                )
                raise ProviderError(
                    "Provider did not return a complete usable answer",
                    code="OUTPUT_LIMIT" if safe_reason == "MAX_TOKENS" else "PROVIDER_REFUSAL",
                    dispatch="sent",
                    finish_reason=safe_reason,
                )
            text = "".join(
                p.get("text", "")
                for p in candidates[0].get("content", {}).get("parts", [])
                if not p.get("thought")
            )
            counts = data.get("usageMetadata", {})
            usage = {
                "input_tokens": counts.get("promptTokenCount", 0),
                "output_tokens": counts.get("candidatesTokenCount", 0) + counts.get("thoughtsTokenCount", 0),
            }
        if isinstance(text, str) and key in text:
            raise ProviderError("Provider returned unsafe output. Reconnect and try a different model.")
        if not text or len(text) > 100_000:
            raise ProviderError("Provider returned no usable bounded text")
        usage = {
            k: v
            for k, v in usage.items()
            if k in {"input_tokens", "output_tokens"} and type(v) is int and v >= 0
        }
        returned = data.get("model", data.get("modelVersion", binding.model))
        result_meta: dict[str, Any] = {
            "provider": provider,
            "requested_model": binding.model,
            "returned_model": returned
            if isinstance(returned, str)
            and re.fullmatch(r"[\w./:-]{1,150}", returned)
            and key not in returned
            else binding.model,
            "usage": usage,
            "estimated_usd": estimated_cost(provider, binding.model, usage),
            "pricing_status": pricing_status(provider, binding.model),
            **meta,
        }
        return text, result_meta


def _anthropic_schema(value: Any) -> Any:
    """Claude's constrained decoder omits bounds; local validators still enforce them."""
    if isinstance(value, list):
        return [_anthropic_schema(item) for item in value]
    if not isinstance(value, dict):
        return value
    omitted = {"minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems"}
    result = {key: _anthropic_schema(item) for key, item in value.items() if key not in omitted}
    constraints = [f"{key}: {value[key]}" for key in omitted if key in value]
    if constraints:
        result["description"] = (result.get("description", "") + " " + "; ".join(constraints)).strip()
    return result

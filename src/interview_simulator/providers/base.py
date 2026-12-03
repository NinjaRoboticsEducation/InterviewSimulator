from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Provider = Literal["local", "google", "openai", "anthropic", "ollama"]
TASKS = ("questions", "evaluation", "coaching", "summary")


class ProviderError(RuntimeError):
    """An intentionally content-free error safe to display or persist."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "PROVIDER_UNAVAILABLE",
        retry_after: float | None = None,
        http_status: int | None = None,
        dispatch: str = "unknown",
        finish_reason: str | None = None,
    ):
        super().__init__(message)
        self.code, self.retry_after, self.http_status = code, retry_after, http_status
        self.dispatch, self.finish_reason = dispatch, finish_reason

    def diagnostic(self) -> dict:
        return {
            "code": self.code,
            "message": str(self),
            "retry_after_seconds": self.retry_after,
            "http_status": self.http_status,
            "dispatch_state": self.dispatch,
            "finish_reason": self.finish_reason,
            "recovery": "switch_provider"
            if self.code
            in {
                "RATE_LIMITED",
                "TEMPORARY_UNAVAILABLE",
                "PROVIDER_UNAVAILABLE",
                "TIMEOUT",
                "AUTHENTICATION_FAILED",
                "PROVIDER_REFUSAL",
            }
            else None,
        }


class Binding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    provider: Provider = "local"
    model: str = Field(default="interview-local", min_length=1, max_length=150, pattern=r"^[\w./:-]+$")
    max_output_tokens: int = Field(default=1024, ge=256, le=8192)
    reasoning: Literal["low", "medium", "high"] | None = None
    connection: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    locality: Literal["local", "cloud"] | None = None

    @property
    def is_cloud(self) -> bool:
        return self.provider != "local" and not (self.provider == "ollama" and self.locality == "local")


class ModelPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    questions: Binding = Binding(max_output_tokens=4096)
    evaluation: Binding = Binding()
    coaching: Binding = Binding(max_output_tokens=2048)
    summary: Binding = Binding(max_output_tokens=2048)
    localization: Binding | None = None
    generate_questions: bool = False
    generate_summary: bool = False
    max_calls: int = Field(default=48, ge=1, le=60)

    @property
    def cloud_providers(self) -> set[str]:
        tasks = ["evaluation", "coaching"]
        if self.generate_questions:
            tasks.append("questions")
        if self.generate_summary:
            tasks.append("summary")
        bindings = [getattr(self, task) for task in tasks]
        bindings.append(self.localization or self.questions)
        return {binding.provider for binding in bindings if binding.is_cloud}


_DEFAULT_PRICING_VERIFIED_UNTIL = date(2027, 12, 31)
_DEFAULT_KNOWN: dict[str, dict[str, dict[str, Any]]] = {
    "google": {
        "gemini-3.8-flash": {"structured": True, "input_rate": 0.75, "output_rate": 3.75},
        "gemini-4-hydrogen": {"structured": True},
        "gemini-4-neon": {"structured": True},
        "gemini-4-carbon": {"structured": True},
    },
    "openai": {
        "gpt-6.1-sol": {"structured": True, "input_rate": 2.0, "output_rate": 10.0},
        "gpt-6-astra": {"structured": True},
        "gpt-6-luna": {"structured": True, "input_rate": 0.1, "output_rate": 0.5},
    },
    "anthropic": {
        "claude-sonnet-5-5": {"structured": True, "input_rate": 2.0, "output_rate": 10.0},
        "claude-opus-5-5": {"structured": True, "input_rate": 4.0, "output_rate": 20.0},
    },
}


def _load_pricing_config() -> tuple[date, dict[str, dict[str, dict[str, Any]]]]:
    config_path = Path(__file__).resolve().parents[3] / "config" / "model-pricing.json"
    try:
        if config_path.is_file():
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cutoff_str = raw.get("pricing_verified_until")
                models = raw.get("models")
                cutoff = (
                    date.fromisoformat(cutoff_str)
                    if isinstance(cutoff_str, str)
                    else _DEFAULT_PRICING_VERIFIED_UNTIL
                )
                if isinstance(models, dict):
                    return cutoff, models
    except (OSError, ValueError, TypeError):
        pass
    return _DEFAULT_PRICING_VERIFIED_UNTIL, _DEFAULT_KNOWN


# This is capability evidence, not the selectable model list. Discovery supplies that list.
# Unknown IDs require a synthetic schema probe before they can be selected.
PRICING_VERIFIED_UNTIL, KNOWN = _load_pricing_config()


def pricing_status(provider: str, model: str, today: date | None = None) -> str:
    """Return whether pricing metadata for this provider/model is verified or unverified."""
    if provider in {"local", "ollama"}:
        return "not_applicable"
    current = today or datetime.now(UTC).date()
    if current > PRICING_VERIFIED_UNTIL:
        return "pricing unverified"
    rates = KNOWN.get(provider, {}).get(model, {})
    if "input_rate" not in rates or "output_rate" not in rates:
        return "pricing unverified"
    return "verified"


def estimated_cost(
    provider: str, model: str, usage: dict[str, int], *, today: date | None = None
) -> float | None:
    # Never silently keep using a research price beyond its validity window.
    if pricing_status(provider, model, today=today) != "verified":
        return None
    rates = KNOWN.get(provider, {}).get(model, {})
    if not {"input_tokens", "output_tokens"} <= usage.keys():
        return None
    return round(
        (
            usage.get("input_tokens", 0) * rates["input_rate"]
            + usage.get("output_tokens", 0) * rates["output_rate"]
        )
        / 1_000_000,
        6,
    )

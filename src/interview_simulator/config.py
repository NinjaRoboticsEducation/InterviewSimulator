from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


def validate_local_model_url(url: str) -> str:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "::1"}
        or parsed.port is None
        or parsed.path != "/v1"
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Use a numeric HTTP loopback llama.cpp /v1 endpoint")
    return url


@dataclass(frozen=True)
class Settings:
    root: Path
    wiki_root: Path
    state_root: Path
    model_url: str = "http://127.0.0.1:8081/v1"
    model_name: str = "interview-local"
    model_path: Path | None = None
    model_api_key: str = "local-only"

    def __post_init__(self) -> None:
        validate_local_model_url(self.model_url)

    @classmethod
    def load(cls, root: Path | None = None) -> Settings:
        project = (root or Path(__file__).resolve().parents[2]).resolve()
        from dotenv import load_dotenv

        # Load only this copy's private settings; shell overrides remain authoritative.
        load_dotenv(project / ".env", override=False)
        native_bins = [
            project / ".native" / tool / "build" / "bin" / child
            for tool in ("llama-server", "whisper-cli")
            for child in ("", "Release")
        ]
        available = [
            str(p)
            for p in native_bins
            if p.is_dir() and not any(parent.is_symlink() for parent in (p, *p.parents))
        ]
        if available:
            current = os.environ.get("PATH", "").split(os.pathsep)
            os.environ["PATH"] = os.pathsep.join(dict.fromkeys([*available, *current]))
        wiki = project / "InterviewWiki"
        if not (wiki / "interviewwiki.yaml").is_file():
            raise FileNotFoundError(f"InterviewWiki configuration is missing: {wiki}")
        url = validate_local_model_url(os.environ.get("INTERVIEW_SIMULATOR_MODEL_URL", cls.model_url))
        state_value = os.environ.get("INTERVIEW_SIMULATOR_STATE_DIR", "").strip()
        state_root = (
            (project / Path(state_value).expanduser()).resolve()
            if state_value
            else project / ".simulator"
        )
        model_value = os.environ.get("INTERVIEW_SIMULATOR_GGUF")
        return cls(
            project,
            wiki,
            state_root,
            url,
            os.environ.get("INTERVIEW_SIMULATOR_MODEL_NAME", "interview-local"),
            (project / Path(model_value).expanduser()).resolve() if model_value else None,
            os.environ.get("INTERVIEW_SIMULATOR_MODEL_API_KEY", "local-only"),
        )

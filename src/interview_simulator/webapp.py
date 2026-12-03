from __future__ import annotations

import asyncio
import hashlib
import subprocess
import wave
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal

from fastapi import APIRouter, FastAPI, File, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from filelock import FileLock
from interviewwiki.errors import InterviewWikiError
from interviewwiki.util import parse_ref
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from .coaching import example_count, role_strategy_brief
from .config import Settings
from .doctor import diagnostics
from .errors import safe_failure
from .files import private_directory, reject_links
from .model_checks import ModelChecks
from .providers import Binding, ModelPlan, ProviderError
from .providers.ollama import ConnectionRequest
from .providers.service import HOSTS
from .report_view import report_html, standalone_html, statistics
from .security import REQUEST_TOKEN, LocalRequestMiddleware
from .speech import Speech

if TYPE_CHECKING:
    from .engine import InterviewEngine


def _build_engine() -> InterviewEngine:
    from .engine import InterviewEngine

    return InterviewEngine(Settings.load())


class _LazyEngine:
    """Defer InterviewEngine & ADK imports until first access while supporting monkeypatching."""

    def __init__(self) -> None:
        object.__setattr__(self, "_instance", None)

    def _get(self) -> InterviewEngine:
        inst = object.__getattribute__(self, "_instance")
        if inst is None:
            inst = _build_engine()
            object.__setattr__(self, "_instance", inst)
        return inst

    def __getattr__(self, name: str) -> Any:
        return getattr(self._get(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self._get(), name, value)

    def __delattr__(self, name: str) -> None:
        delattr(self._get(), name)


_request_engine: ContextVar[Any] = ContextVar("_request_engine", default=None)


def _active_engine() -> Any:
    bound = _request_engine.get()
    return bound if bound is not None else engine


class _BindEngineMiddleware:
    def __init__(self, app: ASGIApp, bound_engine: Any) -> None:
        self.app = app
        self.bound_engine = bound_engine

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        token = _request_engine.set(self.bound_engine)
        try:
            await self.app(scope, receive, send)
        finally:
            _request_engine.reset(token)


@asynccontextmanager
async def lifespan(application: FastAPI):
    active = getattr(application.state, "engine", None)
    if active is None:
        active = engine
    private_directory(active.settings.state_root)
    lock_path = active.settings.state_root / "server.lock"
    reject_links(lock_path)
    lease = FileLock(lock_path, timeout=0)
    with lease:
        active.store.recover_interrupted()
        try:
            yield
        finally:
            await model_checks.close()
            tasks = (
                list(report_tasks.values()) + list(preparation_tasks.values()) + list(coaching_tasks.values())
            )
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            report_tasks.clear()
            preparation_tasks.clear()
            coaching_tasks.clear()
            providers = getattr(active, "providers", None)
            if providers is not None:
                providers.credentials.clear_memory()


router = APIRouter()
engine: Any = _LazyEngine()
speech = Speech()
report_tasks: dict[str, asyncio.Task[Path]] = {}
preparation_tasks: dict[str, asyncio.Task] = {}
coaching_tasks: dict[str, asyncio.Task] = {}
model_checks = ModelChecks()


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    opportunity: str = Field(min_length=3, max_length=200)
    locale: Literal["en", "ja", "zh-Hant"] = "en"
    mode: Literal["exam"] = "exam"
    flow_mode: Literal["fixed", "adaptive"] = "fixed"
    cloud_consent: bool = False
    request_id: str | None = Field(default=None, pattern=r"^[a-f0-9-]{32,36}$")


class AnswerRequest(BaseModel):
    ordinal: int = Field(ge=1, le=10)
    text: str = Field(default="", max_length=6000)
    submission_id: str = Field(min_length=1, max_length=128)
    input_mode: Literal["text", "voice"] = "text"
    skipped: bool = False
    raw_transcript: str | None = Field(default=None, max_length=6000)
    revision: int | None = Field(default=None, ge=0)


class KeyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: SecretStr
    remember: bool = False


class EditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=6000)
    submission_id: str = Field(min_length=1, max_length=128)
    revision: int = Field(ge=0)
    skipped: bool = False


class RevisionRequest(BaseModel):
    revision: int = Field(ge=0)


class CoachStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phase: Literal["pre_interview", "mid_interview", "post_interview", "longitudinal"] = "post_interview"
    cloud_consent: bool = False


class CoachingSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    opportunity: str = Field(min_length=3, max_length=200)
    locale: Literal["en", "ja", "zh-Hant"] = "en"
    phase: Literal["pre_interview", "mid_interview", "post_interview", "longitudinal"] = "pre_interview"
    run_id: str | None = Field(default=None, max_length=128)
    cloud_consent: bool = False


class CoachTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=4000)
    phase: Literal["pre_interview", "mid_interview", "post_interview", "longitudinal"] | None = None
    ordinal: int | None = Field(default=None, ge=1, le=10)
    session_id: str | None = Field(default=None, max_length=128)
    cloud_consent: bool = False


class ActionItemStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["open", "practised", "resolved"]


class GrantCallsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    extra: int = Field(default=12, ge=1, le=24)
    request_id: str | None = Field(default=None, pattern=r"^[a-f0-9-]{32,36}$")


async def invalid_request(_request, _error):
    # FastAPI's default error includes input values, which can contain an entered API key.
    return JSONResponse({"detail": "Invalid request. Check the field values and reload if needed."}, 422)


async def provider_error(_request: Any, error: Exception) -> Response:
    if isinstance(error, ProviderError):
        return JSONResponse(
            {"detail": str(error), "failure": error.diagnostic()},
            429 if error.code == "RATE_LIMITED" else 400,
        )
    return JSONResponse({"detail": "Provider request failed."}, 400)


@router.get("/api/settings")
async def model_settings():
    active = _active_engine()
    local_models = await active.providers.discover("local")
    return {
        "plan": active.providers.plan.model_dump(),
        "credentials": active.providers.credentials.status(),
        "local_model": active.settings.model_name,
        "local_models": local_models,
        "speech_processing": "local_only",
        "ollama_connections": list(active.providers.ollama.profiles.values()),
        "workspace_id": hashlib.sha256(str(active.settings.state_root.resolve()).encode()).hexdigest()[:24],
    }


@router.put("/api/settings")
async def save_model_settings(request: ModelPlan):
    try:
        await _active_engine().providers.save_plan(request)
        return {"saved": True, "plan": request.model_dump()}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/providers/{provider}/connect")
async def connect_provider(provider: str, request: KeyRequest):
    active = _active_engine()
    try:
        models = await active.providers.connect(provider, request.key.get_secret_value(), request.remember)
        return {"models": models, "credentials": active.providers.credentials.status()}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/providers/{provider}/models")
async def provider_models(provider: str, refresh: bool = False):
    try:
        return {"models": await _active_engine().providers.discover(provider, refresh)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/providers/{provider}/reconnect")
async def reconnect_provider(provider: str):
    if provider not in HOSTS:
        raise HTTPException(400, "Unknown provider")
    active = _active_engine()
    key = await asyncio.to_thread(active.providers.credentials.reconnect, provider)
    return {"models": await active.providers.discover(provider, refresh=True, key=key)}


@router.post("/api/providers/{provider}/disconnect")
async def disconnect_provider(provider: str, forget: bool = False):
    if provider not in HOSTS:
        raise HTTPException(400, "Unknown provider")
    active = _active_engine()
    await asyncio.to_thread(active.providers.credentials.disconnect, provider, forget)
    active.providers._catalog.pop(provider, None)
    return {"disconnected": True}


@router.post("/api/providers/probe")
async def probe_model(binding: Binding):
    try:
        return await _active_engine().providers.probe(binding)
    except ProviderError:
        raise
    except Exception as error:  # noqa: BLE001 - never return SDK/model contents or a non-JSON 500.
        return JSONResponse(
            {
                "detail": "Model test did not pass. Choose another model or provider.",
                "failure": safe_failure(error),
            },
            400,
        )


class ModelCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(pattern=r"^[a-f0-9-]{32,36}$")
    binding: Binding


@router.post("/api/model-tests")
async def start_model_check(request: ModelCheckRequest):
    try:
        return model_checks.start(request.request_id, request.binding, _active_engine().providers)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@router.get("/api/model-tests/{job_id}")
async def model_check_status(job_id: str):
    try:
        return model_checks.status(job_id)
    except KeyError as error:
        raise HTTPException(404, "Model test not found. Start another test.") from error


@router.delete("/api/model-tests/{job_id}")
async def stop_model_check(job_id: str):
    try:
        return await model_checks.stop(job_id)
    except KeyError as error:
        raise HTTPException(404, "Model test not found") from error


@router.post("/api/ollama/connections")
async def connect_ollama(request: ConnectionRequest):
    try:
        return await _active_engine().providers.ollama.connect(request)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/ollama/{connection}/models")
async def ollama_models(connection: str):
    try:
        return {"models": await _active_engine().providers.ollama.discover(connection)}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/ollama/inspect")
async def inspect_ollama(binding: Binding):
    try:
        return await _active_engine().providers.ollama.inspect(binding, enforce_locality=False)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/ollama/{connection}/reconnect")
async def reconnect_ollama(connection: str, request: KeyRequest | None = None):
    active = _active_engine()
    try:
        profile = active.providers.ollama.profile(connection)
        credential = profile["credential"]
        if not credential:
            if request:
                raise HTTPException(400, "Create a new connection to add a destination-bound key")
        elif request:
            await asyncio.to_thread(
                active.providers.credentials.set, credential, request.key.get_secret_value(), request.remember
            )
        else:
            await asyncio.to_thread(active.providers.credentials.reconnect, credential)
        active.providers.ollama.disconnected.discard(connection)
        return {"models": await active.providers.ollama.discover(connection)}
    except HTTPException:
        raise
    except (KeyError, ValueError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/ollama/{connection}/disconnect")
async def disconnect_ollama(connection: str, forget: bool = False):
    active = _active_engine()
    try:
        profile = active.providers.ollama.profile(connection)
        if profile["credential"]:
            await asyncio.to_thread(active.providers.credentials.disconnect, profile["credential"], forget)
        active.providers.ollama.disconnected.add(connection)
        return {"disconnected": True}
    except (KeyError, ValueError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc


class RecoveryRequest(RevisionRequest):
    request_id: str = Field(pattern=r"^[a-f0-9-]{32,36}$")


class ReportRevisionRequest(RecoveryRequest):
    plan: ModelPlan
    cloud_consent: bool = False


@router.get("/api/runs")
def list_runs():
    return {"runs": _active_engine().store.list_runs()}


@router.get("/api/runs/{run_id}/view")
def view_run(run_id: str):
    active = _active_engine()
    try:
        saved = active.store.get_run(run_id)
        return {
            **active.review(run_id),
            "locale": saved["locale"],
            "opportunity": saved["opportunity"],
            "flow_mode": saved["flow_mode"],
            "answered": len(saved["answers"]),
            "question": None,
            "greeting": None,
            "closing": None,
            "editable": False,
            "report_error": saved.get("report_error"),
            "preparation_error": saved.get("preparation_error"),
        }
    except KeyError as exc:
        raise HTTPException(404, "Interview not found") from exc


@router.post("/api/runs/{run_id}/preparation/retry")
async def retry_preparation(run_id: str, baseline: bool = False):
    try:
        return await _active_engine().retry_preparation(run_id, baseline)
    except (ValueError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/runs/{run_id}/report/allowance")
def report_allowance(run_id: str, request: RecoveryRequest):
    active = _active_engine()
    try:
        active.store.grant_recovery(run_id, request.request_id, request.revision)
        return {"revision": active.store.get_run(run_id)["revision"]}
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/api/runs/{run_id}/report/revision")
async def revise_report(run_id: str, request: ReportRevisionRequest):
    try:
        task = report_tasks.get(run_id)
        if task and not task.done():
            raise ValueError("Stop the current report worker first")
        state = await _active_engine().revise_report(
            run_id, request.plan, request.revision, request.request_id, request.cloud_consent
        )
        report_tasks.pop(run_id, None)
        return state
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, str(exc)) from exc


def read_report(path: Path) -> str:
    reject_links(path)
    return path.read_text(encoding="utf-8")


@router.get("/", response_class=HTMLResponse)
def home() -> str:
    return HTML.replace("__REQUEST_TOKEN__", REQUEST_TOKEN)


@router.get("/api/opportunities")
def opportunities():
    return [item.__dict__ for item in _active_engine().wiki.list_opportunities()]


@router.get("/api/opportunities/{company}/{opp}/brief")
def opportunity_brief(company: str, opp: str):
    reference = f"{company}/{opp}"
    try:
        parse_ref(reference)
        snapshot = _active_engine().wiki.snapshot(reference)
        return role_strategy_brief(snapshot)
    except (FileNotFoundError, KeyError) as exc:
        raise HTTPException(404, "Opportunity not found") from exc
    except (ValueError, InterviewWikiError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/opportunities/{company}/{opp}/progress")
def opportunity_progress(company: str, opp: str, locale: str | None = None):
    reference = f"{company}/{opp}"
    try:
        parse_ref(reference)
        if locale is not None and locale not in {"en", "ja", "zh-Hant"}:
            raise ValueError("Unsupported language")
        return _active_engine().store.longitudinal_progress(reference, locale)
    except (ValueError, InterviewWikiError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/runs/{run_id}/report/grant-calls")
def grant_report_calls(run_id: str, request: GrantCallsRequest | None = None):
    active = _active_engine()
    extra = request.extra if request else 12
    req_id = request.request_id if request else None
    try:
        if hasattr(active, "grant_report_calls"):
            return active.grant_report_calls(run_id, extra=extra, request_id=req_id)
        return active.store.grant_extra_calls(run_id, extra=extra, request_id=req_id)
    except KeyError as exc:
        raise HTTPException(404, "Interview not found") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/api/runs/{run_id}/coach/start")
async def start_run_coach(run_id: str, request: CoachStartRequest | None = None):
    active = _active_engine()
    phase = request.phase if request else "post_interview"
    consent = request.cloud_consent if request else False
    try:
        return await active.start_coaching_session(run_id=run_id, phase=phase, cloud_consent=consent)
    except KeyError as exc:
        raise HTTPException(404, "Interview not found") from exc
    except (ValueError, FileNotFoundError, InterviewWikiError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/runs/{run_id}/coach")
def get_run_coach(run_id: str):
    active = _active_engine()
    try:
        return active.get_run_coaching(run_id)
    except KeyError as exc:
        raise HTTPException(404, "Interview not found") from exc


@router.post("/api/runs/{run_id}/coach/turns")
async def post_run_coach_turn(run_id: str, request: CoachTurnRequest):
    active = _active_engine()
    key = f"run:{run_id}"
    existing = coaching_tasks.get(key)
    if existing and not existing.done():
        raise HTTPException(409, "A coaching response is already running for this interview")

    async def _run_turn() -> dict[str, Any]:
        session_id = request.session_id
        if not session_id:
            session = await active.start_coaching_session(
                run_id=run_id,
                phase=request.phase or "post_interview",
                cloud_consent=request.cloud_consent,
            )
            session_id = session["session_id"]
        return await active.send_coaching_turn(
            session_id,
            request.message,
            ordinal=request.ordinal,
            cloud_consent=request.cloud_consent,
        )

    task = asyncio.create_task(_run_turn())
    coaching_tasks[key] = task
    try:
        return await task
    except asyncio.CancelledError:
        return JSONResponse(
            {"detail": "Coaching turn stopped.", "failure": safe_failure(asyncio.CancelledError())}, 409
        )
    except KeyError as exc:
        raise HTTPException(404, "Coaching session or interview not found") from exc
    except (ValueError, FileNotFoundError, InterviewWikiError) as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        if coaching_tasks.get(key) is task:
            coaching_tasks.pop(key, None)


@router.post("/api/runs/{run_id}/coach/stop")
async def stop_run_coach(run_id: str):
    key = f"run:{run_id}"
    task = coaching_tasks.get(key)
    if not task or task.done():
        return {"stopped": False}
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    coaching_tasks.pop(key, None)
    return {"stopped": True}


@router.post("/api/coaching/sessions")
async def create_coaching_session_route(request: CoachingSessionRequest):
    active = _active_engine()
    try:
        parse_ref(request.opportunity)
        return await active.start_coaching_session(
            opportunity=request.opportunity,
            locale=request.locale,
            phase=request.phase,
            run_id=request.run_id,
            cloud_consent=request.cloud_consent,
        )
    except KeyError as exc:
        raise HTTPException(404, "Opportunity or interview not found") from exc
    except (ValueError, FileNotFoundError, InterviewWikiError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/coaching/sessions/{session_id}/turns")
async def post_coaching_session_turn(session_id: str, request: CoachTurnRequest):
    active = _active_engine()
    key = f"session:{session_id}"
    existing = coaching_tasks.get(key)
    if existing and not existing.done():
        raise HTTPException(409, "A coaching response is already running for this session")
    task = asyncio.create_task(
        active.send_coaching_turn(
            session_id,
            request.message,
            ordinal=request.ordinal,
            cloud_consent=request.cloud_consent,
        )
    )
    coaching_tasks[key] = task
    try:
        return await task
    except asyncio.CancelledError:
        return JSONResponse(
            {"detail": "Coaching turn stopped.", "failure": safe_failure(asyncio.CancelledError())}, 409
        )
    except KeyError as exc:
        raise HTTPException(404, "Coaching session not found") from exc
    except (ValueError, FileNotFoundError, InterviewWikiError) as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        if coaching_tasks.get(key) is task:
            coaching_tasks.pop(key, None)


@router.post("/api/coaching/sessions/{session_id}/close")
async def close_coaching_session_route(session_id: str):
    key = f"session:{session_id}"
    task = coaching_tasks.get(key)
    if task and not task.done():
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        coaching_tasks.pop(key, None)
    try:
        return _active_engine().store.close_coaching_session(session_id)
    except KeyError as exc:
        raise HTTPException(404, "Coaching session not found") from exc


@router.patch("/api/coaching/action-items/{item_id}")
def patch_action_item_status(item_id: str, request: ActionItemStatusRequest):
    try:
        return _active_engine().store.update_action_item_status(item_id, request.status)
    except KeyError as exc:
        raise HTTPException(404, "Action item not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/active")
def active():
    return {"run_id": _active_engine().store.active_run()}


@router.get("/api/recent")
def recent():
    return {"run_id": _active_engine().store.recent_run()}


@router.get("/api/history")
def history(opportunity: str, locale: str = "en"):
    try:
        parse_ref(opportunity)
        if locale not in {"en", "ja", "zh-Hant"}:
            raise ValueError("Unsupported language")
        return _active_engine().store.practice_profile(opportunity, locale)
    except (ValueError, InterviewWikiError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/doctor")
def doctor(verify_hash: bool = False):
    return diagnostics(_active_engine().settings, verify_hash=verify_hash)


@router.get("/api/speech")
def speech_status():
    # A fast readiness check: do not hash a multi-gigabyte LLM to enable audio controls.
    return speech.capabilities()


@router.post("/api/runs")
async def start(request: StartRequest):
    active = _active_engine()
    try:
        plan = active.providers.plan
        cloud = bool(plan.cloud_providers)
        if cloud and not request.cloud_consent:
            raise ValueError(
                "Confirm that selected job/profile facts and answer text may be sent to your providers. Audio stays local."
            )
        if request.request_id and request.request_id in preparation_tasks:
            raise HTTPException(409, "Preparation is already running")
        task = asyncio.create_task(
            active.start(
                request.opportunity,
                request.locale,
                request.mode,
                request.flow_mode,
                request.cloud_consent,
                request.request_id,
            )
        )
        if request.request_id:
            preparation_tasks[request.request_id] = task
        try:
            return await task
        except asyncio.CancelledError:
            return JSONResponse(
                {"detail": "Preparation stopped.", "failure": safe_failure(asyncio.CancelledError())}, 409
            )
        finally:
            if request.request_id:
                preparation_tasks.pop(request.request_id, None)
    except (ValueError, FileNotFoundError, KeyError, InterviewWikiError, RuntimeError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/preparations/{request_id}/cancel")
async def cancel_preparation(request_id: str):
    active = _active_engine()
    task = preparation_tasks.get(request_id)
    if task and not task.done():
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    run_id = active.store.request_run(request_id)
    if run_id:
        try:
            saved = active.store.get_run(run_id)
            if saved["status"] not in {"cancelled", "answered"}:
                await active.action(run_id, "cancel", saved["revision"])
        except KeyError as exc:
            raise HTTPException(404, "Interview not found") from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
    return {"cancelled": True}


@router.get("/api/runs/{run_id}")
async def state(run_id: str):
    try:
        return await _active_engine().state(run_id)
    except (ValueError, KeyError, RuntimeError) as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/api/runs/{run_id}/answers")
async def answer(run_id: str, request: AnswerRequest):
    try:
        return await _active_engine().submit(
            run_id,
            request.ordinal,
            request.text,
            request.submission_id,
            request.input_mode,
            request.skipped,
            request.raw_transcript,
            request.revision,
        )
    except (ValueError, KeyError, RuntimeError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/runs/{run_id}/review")
def review_answers(run_id: str):
    try:
        return _active_engine().review(run_id)
    except KeyError as exc:
        raise HTTPException(404, "Interview not found") from exc


@router.put("/api/runs/{run_id}/answers/{ordinal}")
async def edit_answer(run_id: str, ordinal: int, request: EditRequest):
    try:
        return await _active_engine().edit(
            run_id, ordinal, request.text, request.submission_id, request.revision, request.skipped
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/api/runs/{run_id}/actions/{action}")
async def interview_action(run_id: str, action: str, request: RevisionRequest):
    try:
        return await _active_engine().action(run_id, action, request.revision)
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/api/runs/{run_id}/present/{ordinal}/{event_id}")
def acknowledge(run_id: str, ordinal: int, event_id: str):
    try:
        _active_engine().store.acknowledge_presentation(run_id, ordinal, event_id)
        return {"acknowledged": True}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/runs/{run_id}/report")
async def report(run_id: str):
    try:
        path = await _active_engine().evaluate(run_id)
        return {"path": str(path), "report": read_report(path)}
    except (ValueError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/api/runs/{run_id}/report/start")
async def start_report(run_id: str, request: RevisionRequest | None = None):
    active = _active_engine()
    try:
        run = active.store.get_run(run_id)
        if len(run["answers"]) != 10:
            raise ValueError("Complete or skip all ten questions first")
        active.store.lock_scoring(run_id, request.revision if request else None)
        task = report_tasks.get(run_id)
        if task is None or task.done():
            report_tasks[run_id] = asyncio.create_task(active.evaluate(run_id))
        return {"started": True}
    except (ValueError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/runs/{run_id}/report/status")
def report_status(run_id: str):
    active = _active_engine()
    try:
        run = active.store.get_run(run_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    task = report_tasks.get(run_id)
    status = "idle"
    result: dict[str, str] = {}
    if task:
        if not task.done():
            status = "running"
        elif task.cancelled():
            status = "interrupted"
        elif (failure := task.exception()) is not None:
            status = "failed"
            result["error"] = safe_failure(failure)["message"]
        else:
            path = task.result()
            status = "done"
            result = {"path": str(path), "report": read_report(path)}
    elif run["status"] == "answered":
        try:
            latest = active.latest_report(run_id)
            if latest:
                status = "done"
                result = {"path": str(latest), "report": read_report(latest)}
        except (ValueError, OSError):
            status = "failed"
            result["error"] = (
                "Saved report export needs repair. Resume report work; answers and scores remain saved."
            )
    return {
        "status": status,
        "report_state": run.get("report_state", "idle"),
        "assessed": sum("score" in evaluation for evaluation in run["evaluations"].values()),
        "processed": len(run["evaluations"]),
        "examples_ready": example_count(run),
        "failure": run.get("report_error"),
        "assessment_version": run.get("assessment_version", 0),
        **result,
        **(
            {"html": report_html(result["report"], run), "statistics": statistics(run)}
            if "report" in result
            else {}
        ),
    }


@router.post("/api/runs/{run_id}/report/stop")
async def stop_report(run_id: str):
    active = _active_engine()
    try:
        active.store.get_run(run_id)
    except KeyError as exc:
        raise HTTPException(404, "Interview not found") from exc
    task = report_tasks.get(run_id)
    if not task or task.done():
        return {"stopped": False, "message": "No report is running; saved state is unchanged."}
    task.cancel()
    # Wait until the worker releases its lock before allowing a retry. Only the
    # scoring worker owns report-state transitions, including interruption.
    await asyncio.gather(task, return_exceptions=True)
    current = active.store.get_run(run_id)
    if current.get("report_state") == "running":
        active.store.report_state(run_id, "interrupted")
    return {"stopped": True, "message": "Completed scores remain saved; answers remain locked."}


@router.get("/api/runs/{run_id}/report/download")
def download_report(run_id: str, format: Literal["md", "html"] = "md"):
    active = _active_engine()
    try:
        path = active.latest_report(run_id)
        if not path:
            raise ValueError("No saved report yet")
        text = read_report(path)
        run = active.store.get_run(run_id)
        complete = statistics(run)["complete"]
        filename = "interview-report" if complete else "interview-report-draft"
        if format == "html":
            css = (Path(__file__).parent / "static/style.css").read_text(encoding="utf-8")
            text = standalone_html(text, run, css)
        return Response(
            text,
            media_type="text/html" if format == "html" else "text/markdown",
            headers={"Content-Disposition": f'attachment; filename="{filename}.{format}"'},
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(404, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(404, "Saved report file is unavailable") from exc


@router.post("/api/transcribe/{locale}")
async def transcribe(locale: str, audio: Annotated[UploadFile, File()]):
    try:
        data = await audio.read(20_000_001)
        return await _active_engine().run_native(speech.transcribe_segment, data, locale)
    except (
        ValueError,
        RuntimeError,
        OSError,
        wave.Error,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
    ) as exc:
        raise HTTPException(400, str(exc)) from exc
    finally:
        await audio.close()


@router.get("/api/runs/{run_id}/question-audio")
async def question_audio(run_id: str, ordinal: int | None = None):
    active = _active_engine()
    try:
        if ordinal is not None:
            saved = active.store.get_run(run_id)
            if not 1 <= ordinal <= len(saved["answers"]):
                raise ValueError("Choose a confirmed earlier question")
            text, locale = saved["questions"][ordinal - 1]["text"], saved["locale"]
        else:
            current = await active.state(run_id)
            if not current["question"]:
                raise ValueError("No active question")
            text, locale = current["question"]["text"], current["locale"]
        data = await active.run_native(speech.speak, text, locale)
        return Response(data, media_type="audio/wav")
    except (
        ValueError,
        RuntimeError,
        KeyError,
        OSError,
        wave.Error,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
    ) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/runs/{run_id}/ceremony-audio/{kind}")
async def ceremony_audio(run_id: str, kind: str):
    active = _active_engine()
    try:
        if kind not in {"greeting", "closing"}:
            raise ValueError("Unknown interview utterance")
        current = await active.state(run_id)
        if not current[kind]:
            raise ValueError("This utterance is not active")
        return Response(
            await active.run_native(speech.speak, current[kind], current["locale"]), media_type="audio/wav"
        )
    except (
        ValueError,
        RuntimeError,
        KeyError,
        OSError,
        wave.Error,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
    ) as exc:
        raise HTTPException(400, str(exc)) from exc


def create_app(custom_engine: Any = None) -> FastAPI:
    application = FastAPI(
        title="Interview Simulator", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan
    )
    application.state.engine = custom_engine
    if custom_engine is not None:
        application.add_middleware(_BindEngineMiddleware, bound_engine=custom_engine)
    application.add_middleware(LocalRequestMiddleware)
    application.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    application.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
    application.add_exception_handler(RequestValidationError, invalid_request)
    application.add_exception_handler(ProviderError, provider_error)
    application.include_router(router)
    return application


app = create_app()
HTML = (Path(__file__).parent / "static/index.html").read_text(encoding="utf-8")

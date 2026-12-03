from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from interview_simulator import webapp
from interview_simulator.webapp import app


def test_local_browser_and_diagnostics_are_available(tmp_path):
    from test_interview_flow import make_engine

    isolated = make_engine(tmp_path)
    client = TestClient(
        webapp.create_app(isolated),
        base_url="http://127.0.0.1",
        headers={"X-Interview-Token": webapp.REQUEST_TOKEN},
    )
    page = client.get("/")
    assert page.status_code == 200
    assert "Start practice" in page.text
    assert "Adaptive question order" in page.text
    csp = page.headers.get("content-security-policy", "")
    assert "style-src 'self'" in csp
    assert "'unsafe-inline'" not in csp
    diagnostics = client.get("/api/doctor")
    assert diagnostics.status_code == 200
    assert diagnostics.json()["model_endpoint"].startswith("http://127.0.0.1:")


def test_report_job_runs_in_background_and_exposes_result(monkeypatch, tmp_path):
    from test_interview_flow import make_engine

    isolated = make_engine(tmp_path)
    report = tmp_path / "report.md"
    run = {
        "answers": [{"skipped": False}] * 10,
        "evaluations": {1: {"score": 75}},
        "questions": [
            {"category": c}
            for c in ("personal", "professionalism", "portfolio", "role", "company")
            for _ in range(2)
        ],
        "locale": "en",
    }
    monkeypatch.setattr(isolated.store, "get_run", lambda run_id: run)
    monkeypatch.setattr(isolated.store, "lock_scoring", lambda *args: {})

    async def evaluate(run_id):
        await asyncio.sleep(0.02)
        report.write_text("# Report\n", encoding="utf-8")
        return report

    monkeypatch.setattr(isolated, "evaluate", evaluate)
    webapp.report_tasks.clear()
    with TestClient(
        webapp.create_app(isolated),
        base_url="http://127.0.0.1",
        headers={"X-Interview-Token": webapp.REQUEST_TOKEN},
    ) as client:
        assert client.post("/api/runs/synthetic/report/start").status_code == 200
        for _ in range(20):
            result = client.get("/api/runs/synthetic/report/status").json()
            if result["status"] == "done":
                break
            import time

            time.sleep(0.01)
        assert result["status"] == "done"
        assert result["assessed"] == 1
        assert result["report"] == "# Report\n"
    webapp.report_tasks.clear()


def test_speech_readiness_does_not_require_model_fingerprinting(monkeypatch):
    monkeypatch.setattr(
        webapp.speech, "capabilities", lambda: {"asr_ready": False, "tts_by_language": {"en": True}}
    )
    monkeypatch.setattr(
        webapp, "diagnostics", lambda _: (_ for _ in ()).throw(AssertionError("must not hash LLM"))
    )
    client = TestClient(app, base_url="http://127.0.0.1", headers={"X-Interview-Token": webapp.REQUEST_TOKEN})
    result = client.get("/api/speech")
    assert result.status_code == 200
    assert result.json()["tts_by_language"]["en"] is True
    assert client.get("/api/speech", headers={"X-Interview-Token": "wrong"}).status_code == 403


def test_report_error_never_returns_sdk_prompt_or_key(monkeypatch, tmp_path):
    from test_interview_flow import make_engine
    from test_refinement import answered

    engine = make_engine(tmp_path)
    run_id = answered(engine.store, engine.wiki.snapshot("example/engineer"))
    monkeypatch.setattr(webapp, "engine", engine)

    class FailedTask:
        def done(self):
            return True

        def cancelled(self):
            return False

        def exception(self):
            return RuntimeError("synthetic-secret-key and private fictional answer")

    monkeypatch.setitem(webapp.report_tasks, run_id, FailedTask())
    result = webapp.report_status(run_id)
    assert result["status"] == "failed"
    assert "synthetic-secret-key" not in str(result) and "private fictional answer" not in str(result)


def test_doctor_caches_model_sha256_and_supports_verify_hash(tmp_path):
    from interview_simulator.config import Settings
    from interview_simulator.doctor import _FINGERPRINT_CACHE, diagnostics

    model_file = tmp_path / "synthetic.gguf"
    model_file.write_bytes(b"synthetic-gguf-content")
    settings = Settings(tmp_path, tmp_path / "InterviewWiki", tmp_path / ".simulator", model_path=model_file)
    _FINGERPRINT_CACHE.clear()

    # Cold call without verify_hash skips multi-GB hashing.
    cold = diagnostics(settings)
    assert cold["model"]["exists"] is True
    assert cold["model"]["sha256"] is None
    assert cold["model"]["sha256_cached"] is False

    # Opt-in verify_hash computes and persists the digest.
    verified = diagnostics(settings, verify_hash=True)
    digest = verified["model"]["sha256"]
    assert isinstance(digest, str) and len(digest) == 64
    assert verified["model"]["sha256_cached"] is False
    assert (settings.state_root / "model-fingerprints.json").is_file()

    # Subsequent default call hits cache (even after clearing in-memory cache).
    _FINGERPRINT_CACHE.clear()
    warm = diagnostics(settings)
    assert warm["model"]["sha256"] == digest
    assert warm["model"]["sha256_cached"] is True

    # Modifying the file invalidates the cached digest.
    model_file.write_bytes(b"synthetic-gguf-content-updated")
    _FINGERPRINT_CACHE.clear()
    invalidated = diagnostics(settings)
    assert invalidated["model"]["sha256"] is None


def test_stop_report_rereads_state_after_await_and_preserves_complete(monkeypatch, tmp_path):
    from test_interview_flow import make_engine
    from test_refinement import answered

    isolated = make_engine(tmp_path)
    run_id = answered(isolated.store, isolated.wiki.snapshot("example/engineer"))
    isolated.store.lock_scoring(run_id)
    monkeypatch.setattr(webapp, "engine", isolated)

    async def exercise():
        started = asyncio.Event()

        async def finishing_worker():
            started.set()
            try:
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                # Worker commits completion right as cancellation arrives.
                isolated.store.report_state(run_id, "complete")
                raise

        task = asyncio.create_task(finishing_worker())
        await started.wait()
        webapp.report_tasks[run_id] = task
        try:
            result = await webapp.stop_report(run_id)
            assert result["stopped"] is True
            assert isolated.store.get_run(run_id)["report_state"] == "complete"
        finally:
            webapp.report_tasks.pop(run_id, None)

    asyncio.run(exercise())


def test_ollama_download_and_cancel_errors_return_clean_http_json(monkeypatch, tmp_path):
    from test_interview_flow import make_engine

    from interview_simulator.providers import ProviderService

    isolated = make_engine(tmp_path)
    isolated.providers = ProviderService(isolated.settings)
    client = TestClient(
        webapp.create_app(isolated),
        base_url="http://127.0.0.1",
        headers={"X-Interview-Token": webapp.REQUEST_TOKEN},
    )
    assert client.post("/api/ollama/missing-conn/reconnect").status_code == 400
    assert client.post("/api/ollama/missing-conn/disconnect").status_code == 400

    # Missing report file on disk returns clean 404 JSON instead of 500.
    monkeypatch.setattr(isolated, "latest_report", lambda run_id: tmp_path / "vanished-report.md")
    dl = client.get("/api/runs/missing-run/report/download")
    assert dl.status_code == 404
    assert "detail" in dl.json()

    # Revision conflict on cancel_preparation returns 409 JSON instead of 500.
    monkeypatch.setattr(isolated.store, "request_run", lambda req_id: "run-conflict")
    monkeypatch.setattr(isolated.store, "get_run", lambda run_id: {"status": "active", "revision": 1})

    async def conflict(*args):
        raise ValueError("This interview changed in another tab.")

    monkeypatch.setattr(isolated, "action", conflict)
    res = client.post("/api/preparations/req-conflict/cancel")
    assert res.status_code == 409
    assert "detail" in res.json()


def test_opportunity_brief_endpoint_returns_pii_free_brief_and_handles_errors(monkeypatch, tmp_path):
    from test_interview_flow import make_engine

    isolated = make_engine(tmp_path)
    base_snapshot = isolated.wiki.snapshot("example/engineer")
    base_snapshot["snapshot_version"] = 2
    base_snapshot["inputs"]["match_analysis"] = {
        "matches": [
            {"requirement_id": "req-1", "status": "match", "analysis": "Strong Python track record."},
            {"requirement_id": "req-2", "status": "gap", "analysis": "Limited robotics hardware exposure."},
        ],
        "swot": {
            "strengths": [{"text": "Deep Python delivery", "fact_ids": ["fact-abc"]}],
            "weaknesses": ["No hardware bring-up"],
            "opportunities": ["Platform leadership"],
            "threats": ["Ramp-up timeline"],
        },
        "recruiter_concerns": [{"text": "Hardware ramp-up", "requirement_ids": ["req-2"]}],
        "preparation_strategy": ["Prepare concrete reliability examples"],
    }
    base_snapshot["inputs"]["claim_ledger"] = {
        "claims": [
            {
                "claim_id": "claim-1",
                "validation": "candidate-confirmation-required",
                "statement": "Confirm benchmark latency figure",
            }
        ]
    }
    base_snapshot["inputs"]["resume_content"] = {
        "candidate": {"name": "Alex Example"},
        "locales": {
            "en": {
                "signals": [{"block_id": "sig-1", "label": "Reliability", "text": "99.9% uptime services"}],
                "professional_experience": [{"block_id": "exp-1", "role": "Engineer"}],
            }
        },
    }

    def fake_snapshot(reference: str):
        if reference == "example/engineer":
            return base_snapshot
        if reference == "example/unready":
            raise ValueError("Opportunity is not ready")
        raise FileNotFoundError(reference)

    monkeypatch.setattr(isolated.wiki, "snapshot", fake_snapshot)
    client = TestClient(
        webapp.create_app(isolated),
        base_url="http://127.0.0.1",
        headers={"X-Interview-Token": webapp.REQUEST_TOKEN},
    )

    ok = client.get("/api/opportunities/example/engineer/brief")
    assert ok.status_code == 200
    body = ok.json()
    assert body["snapshot_version"] == 2
    assert body["requirements_summary"]["match"] == 1
    assert body["requirements_summary"]["gap"] == 1
    assert len(body["recruiter_concerns"]) == 1
    assert body["swot"]["strengths"] == ["Deep Python delivery"]
    assert len(body["confirmation_required_claims"]) == 1
    assert "email" not in str(body) and "phone" not in str(body)

    unready = client.get("/api/opportunities/example/unready/brief")
    assert unready.status_code == 400
    assert "not ready" in unready.json()["detail"].lower()

    missing = client.get("/api/opportunities/example/missing/brief")
    assert missing.status_code == 404

    invalid = client.get("/api/opportunities/bad slug/role/brief")
    assert invalid.status_code == 400


def test_phase3_progress_coaching_action_items_and_grant_calls_routes(monkeypatch, tmp_path):
    from test_interview_flow import make_engine
    from test_refinement import answered

    isolated = make_engine(tmp_path)
    run_id = answered(isolated.store, isolated.wiki.snapshot("example/engineer"))
    isolated.store.lock_scoring(run_id)
    isolated.store.report_state(run_id, "incomplete")

    # Wire deterministic stubs for engine coaching orchestration methods.
    async def start_session(**kwargs):
        return isolated.store.create_coaching_session(
            kwargs.get("opportunity") or "example/engineer",
            kwargs.get("locale") or "en",
            kwargs.get("phase") or "post_interview",
            run_id=kwargs.get("run_id"),
        )

    async def send_turn(session_id, message, *, ordinal=None, cloud_consent=False):
        isolated.store.append_coaching_turn(session_id, "user", message, ordinal=ordinal)
        reply = isolated.store.append_coaching_turn(
            session_id,
            "assistant",
            "Grounded coaching advice.",
            ordinal=ordinal,
            grounded_fact_ids=["fact-abc"],
        )
        return {"session_id": session_id, "turn": reply, "reply": reply["content"]}

    def get_run_coaching(rid):
        isolated.store.get_run(rid)
        sessions = isolated.store.list_coaching_sessions(run_id=rid)
        return {
            "sessions": sessions,
            "active_session": sessions[0] if sessions else None,
            "action_items": isolated.store.list_action_items(source_run_id=rid),
        }

    monkeypatch.setattr(isolated, "start_coaching_session", start_session, raising=False)
    monkeypatch.setattr(isolated, "send_coaching_turn", send_turn, raising=False)
    monkeypatch.setattr(isolated, "get_run_coaching", get_run_coaching, raising=False)

    client = TestClient(
        webapp.create_app(isolated),
        base_url="http://127.0.0.1",
        headers={"X-Interview-Token": webapp.REQUEST_TOKEN},
    )

    # Progress route
    prog = client.get("/api/opportunities/example/engineer/progress?locale=en")
    assert prog.status_code == 200
    assert prog.json()["total_runs"] == 1

    # Grant +12 calls route
    granted = client.post(f"/api/runs/{run_id}/report/grant-calls", json={"extra": 12})
    assert granted.status_code == 200
    assert granted.json()["extra_calls"] == 12

    # Run coaching routes
    started = client.post(f"/api/runs/{run_id}/coach/start", json={"phase": "post_interview"})
    assert started.status_code == 200
    session_id = started.json()["session_id"]

    turn = client.post(
        f"/api/runs/{run_id}/coach/turns",
        json={"session_id": session_id, "message": "How do I strengthen Q1?", "ordinal": 1},
    )
    assert turn.status_code == 200
    assert turn.json()["reply"] == "Grounded coaching advice."

    fetched = client.get(f"/api/runs/{run_id}/coach")
    assert fetched.status_code == 200
    assert len(fetched.json()["sessions"]) == 1

    stopped = client.post(f"/api/runs/{run_id}/coach/stop")
    assert stopped.status_code == 200 and stopped.json()["stopped"] is False

    # Standalone coaching session routes
    standalone = client.post(
        "/api/coaching/sessions",
        json={"opportunity": "example/engineer", "locale": "en", "phase": "pre_interview"},
    )
    assert standalone.status_code == 200
    sid2 = standalone.json()["session_id"]
    turn2 = client.post(f"/api/coaching/sessions/{sid2}/turns", json={"message": "Top recruiter concerns?"})
    assert turn2.status_code == 200
    closed = client.post(f"/api/coaching/sessions/{sid2}/close")
    assert closed.status_code == 200 and closed.json()["status"] == "closed"

    # Action item status PATCH route
    item = isolated.store.upsert_action_items(
        "example/engineer",
        "en",
        [{"title": "Rehearse STAR", "action_text": "Tighten result"}],
        source_run_id=run_id,
    )[0]
    patched = client.patch(f"/api/coaching/action-items/{item['item_id']}", json={"status": "resolved"})
    assert patched.status_code == 200 and patched.json()["status"] == "resolved"

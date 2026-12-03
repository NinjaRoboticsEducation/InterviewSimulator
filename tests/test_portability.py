from __future__ import annotations

import asyncio
import zipfile

import pytest
from test_interview_flow import FakeWiki, make_engine

from interview_simulator.config import Settings
from interview_simulator.portability import delete_run, export_state, import_state


def test_verified_backup_restore_and_selective_delete(monkeypatch, tmp_path):
    monkeypatch.setattr("interview_simulator.portability.WikiAdapter", lambda path: FakeWiki(path.parent))
    source = tmp_path / "source"
    target = tmp_path / "target"
    source.mkdir()
    target.mkdir()
    engine = make_engine(source)

    async def prepare():
        state = await engine.start("example/engineer", "en")
        engine.store.acknowledge_presentation(state["run_id"], 1, state["question"]["event_id"])
        await engine.submit(state["run_id"], 1, "I built a test service", "one")
        return state["run_id"]

    run_id = asyncio.run(prepare())
    archive = tmp_path / "private-backup.zip"
    export_state(engine.settings, archive)
    assert archive.is_file()
    with pytest.raises(FileExistsError):
        export_state(engine.settings, archive)
    target_settings = Settings(target, target / "InterviewWiki", target / ".simulator")
    import_state(target_settings, archive)
    restored = make_engine(target)
    assert restored.store.get_run(run_id)["answers"][0]["text"] == "I built a test service"
    assert asyncio.run(restored.state(run_id))["question"]["ordinal"] == 2
    with pytest.raises(ValueError, match="empty"):
        import_state(target_settings, archive)
    delete_run(target_settings, run_id)
    with pytest.raises(KeyError):
        restored.store.get_run(run_id)
    assert not (target / "Simulations" / run_id).exists()


def test_archive_rejects_traversal_before_writing(monkeypatch, tmp_path):
    monkeypatch.setattr("interview_simulator.portability.WikiAdapter", lambda path: FakeWiki(path.parent))
    target = tmp_path / "target"
    target.mkdir()
    archive = tmp_path / "hostile.zip"
    with zipfile.ZipFile(archive, "w") as file:
        file.writestr("manifest.json", '{"format":1,"files":{"../outside":"sha256:bad"},"runs":[]}')
        file.writestr("../outside", "bad")
    with pytest.raises(ValueError, match="Unsafe"):
        import_state(Settings(target, target / "InterviewWiki", target / ".simulator"), archive)
    assert not (tmp_path / "outside").exists()


def test_report_manifest_verifies_and_detects_tampering(monkeypatch, tmp_path):
    from interview_simulator.portability import verify_run

    engine = make_engine(tmp_path)
    monkeypatch.setattr("interview_simulator.portability.WikiAdapter", lambda path: FakeWiki(path.parent))

    class Assessor:
        async def evaluate(self, question, answer, facts, requirement):
            return {
                "score": 75.0,
                "scores": {
                    key: 3 for key in ("relevance", "specificity", "reasoning", "clarity", "reflection")
                },
                "quote": answer,
                "strength": "Clear",
                "improvement": "Add a result",
                "reason": "Relevant",
                "fact_ids": [],
            }

        async def coach(self, question, answer, facts, assessment):
            return {
                "example": "Verified example",
                "why_it_works": "Grounded",
                "outline": "Context, action, result",
                "next_action": "Practise",
                "fact_ids": [],
            }

    engine.adk = Assessor()

    async def exercise():
        state = await engine.start("example/engineer", "en")
        for ordinal in range(1, 11):
            engine.store.acknowledge_presentation(state["run_id"], ordinal, state["question"]["event_id"])
            state = await engine.submit(state["run_id"], ordinal, "Answer", str(ordinal))
        return state["run_id"], await engine.evaluate(state["run_id"])

    run_id, report = asyncio.run(exercise())
    assert verify_run(engine.settings, run_id)["status"] == "complete"
    report.write_text("tampered")
    with pytest.raises(ValueError, match="checksum"):
        verify_run(engine.settings, run_id)


def test_import_state_validates_adk_db_integrity_and_rolls_back_on_error(monkeypatch, tmp_path):
    monkeypatch.setattr("interview_simulator.portability.WikiAdapter", lambda path: FakeWiki(path.parent))
    source = tmp_path / "source"
    source.mkdir()
    engine = make_engine(source)

    async def prepare():
        state = await engine.start("example/engineer", "en")
        engine.store.acknowledge_presentation(state["run_id"], 1, state["question"]["event_id"])
        await engine.submit(state["run_id"], 1, "I built a test service", "one")
        return state["run_id"]

    run_id = asyncio.run(prepare())
    archive = tmp_path / "backup.zip"
    export_state(engine.settings, archive)

    # 1. Corrupt adk-sessions.sqlite in a copy of the archive -> rejected by PRAGMA integrity_check.
    corrupt_archive = tmp_path / "corrupt-adk.zip"
    import hashlib
    import json

    with zipfile.ZipFile(archive, "r") as zin, zipfile.ZipFile(corrupt_archive, "w") as zout:
        manifest = json.loads(zin.read("manifest.json"))
        for item in zin.namelist():
            if item == "manifest.json":
                continue
            if item == "state/adk-sessions.sqlite":
                bad_bytes = b"not-a-valid-sqlite-database"
                manifest["files"][item] = "sha256:" + hashlib.sha256(bad_bytes).hexdigest()
                zout.writestr(item, bad_bytes)
            else:
                zout.writestr(item, zin.read(item))
        zout.writestr("manifest.json", json.dumps(manifest, sort_keys=True))

    target1 = tmp_path / "target1"
    target1.mkdir()
    with pytest.raises(ValueError, match="integrity check"):
        import_state(Settings(target1, target1 / "InterviewWiki", target1 / ".simulator"), corrupt_archive)
    assert not (target1 / "Simulations" / run_id).exists()

    # 2. Failure during SQLite copy rolls back already-copied Simulations folder.
    target2 = tmp_path / "target2"
    target2.mkdir()
    import shutil as _shutil

    def fail_copy2(src, dst, *args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(_shutil, "copy2", fail_copy2)
    with pytest.raises(OSError, match="disk full"):
        import_state(Settings(target2, target2 / "InterviewWiki", target2 / ".simulator"), archive)
    assert not (target2 / "Simulations" / run_id).exists()
    assert not (target2 / ".simulator" / "question-bank.sqlite").exists()

    # 3. Stream-read decompressed byte cap rejects oversized entry.
    monkeypatch.setattr("interview_simulator.portability._MAX_ENTRY_BYTES", 64)
    target3 = tmp_path / "target3"
    target3.mkdir()
    with pytest.raises(ValueError, match="too large"):
        import_state(Settings(target3, target3 / "InterviewWiki", target3 / ".simulator"), archive)


def test_portability_v2_roundtrip_v1_compat_and_coaching_cleanup(monkeypatch, tmp_path):
    import json

    from interview_simulator.portability import clear_history

    monkeypatch.setattr("interview_simulator.portability.WikiAdapter", lambda path: FakeWiki(path.parent))
    source = tmp_path / "source"
    source.mkdir()
    engine = make_engine(source)

    async def prepare():
        state = await engine.start("example/engineer", "en")
        engine.store.acknowledge_presentation(state["run_id"], 1, state["question"]["event_id"])
        await engine.submit(state["run_id"], 1, "I built a test service", "one")
        return state["run_id"]

    run_id = asyncio.run(prepare())
    # Add coaching session, turn, action item, and evidence-followups.md
    sess = engine.store.create_coaching_session("example/engineer", "en", "post_interview", run_id=run_id)
    engine.store.append_coaching_turn(sess["session_id"], "user", "Review my answer")
    engine.store.upsert_action_items(
        "example/engineer",
        "en",
        [{"title": "Practice STAR", "action_text": "Tighten result framing"}],
        source_run_id=run_id,
        source_session_id=sess["session_id"],
    )
    sim_dir = FakeWiki(source).simulation_dir("example/engineer", run_id)
    (sim_dir / "evidence-followups.md").write_text("# Evidence Follow-ups\n", encoding="utf-8")

    archive_v2 = tmp_path / "backup-v2.zip"
    export_state(engine.settings, archive_v2)
    with zipfile.ZipFile(archive_v2) as zf:
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["format"] == 2
        assert len(manifest["coaching_sessions"]) == 1
        assert any(name.endswith("evidence-followups.md") for name in manifest["files"])

    # Restore v2 archive cleanly
    target_v2 = tmp_path / "target_v2"
    target_v2.mkdir()
    target_settings = Settings(target_v2, target_v2 / "InterviewWiki", target_v2 / ".simulator")
    import_state(target_settings, archive_v2)
    restored = make_engine(target_v2)
    assert len(restored.store.list_coaching_sessions(run_id=run_id)) == 1
    assert len(restored.store.list_action_items(source_run_id=run_id)) == 1
    assert (
        FakeWiki(target_v2).simulation_dir("example/engineer", run_id) / "evidence-followups.md"
    ).is_file()

    # delete_run cleans up coaching sessions and action items
    delete_run(target_settings, run_id)
    assert restored.store.list_coaching_sessions(run_id=run_id) == []
    assert restored.store.list_action_items(source_run_id=run_id) == []

    # Backward compatibility: format=1 archive still imports cleanly
    archive_v1 = tmp_path / "backup-v1.zip"
    with zipfile.ZipFile(archive_v2, "r") as zin, zipfile.ZipFile(archive_v1, "w") as zout:
        m = json.loads(zin.read("manifest.json"))
        m["format"] = 1
        m.pop("coaching_sessions", None)
        for item in zin.namelist():
            if item != "manifest.json":
                zout.writestr(item, zin.read(item))
        zout.writestr("manifest.json", json.dumps(m, sort_keys=True))

    target_v1 = tmp_path / "target_v1"
    target_v1.mkdir()
    v1_settings = Settings(target_v1, target_v1 / "InterviewWiki", target_v1 / ".simulator")
    import_state(v1_settings, archive_v1)
    assert make_engine(target_v1).store.get_run(run_id)["run_id"] == run_id
    clear_history(v1_settings)
    assert make_engine(target_v1).store.list_coaching_sessions() == []

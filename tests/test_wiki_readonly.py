from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml
from interviewwiki.artifacts import iter_preparation_artifacts
from interviewwiki.service import InterviewWikiService
from interviewwiki.util import sha256_file

import interview_simulator.wiki as simulator_wiki
from interview_simulator.wiki import WikiAdapter

INTERVIEWWIKI_ROOT = Path(__file__).resolve().parents[1] / "InterviewWiki"


def _make_minimal_wiki(tmp_path: Path) -> Path:
    wiki = tmp_path / "InterviewWiki"
    wiki.mkdir(parents=True)
    shutil.copy2(INTERVIEWWIKI_ROOT / "interviewwiki.yaml", wiki / "interviewwiki.yaml")
    settings = yaml.safe_load((wiki / "interviewwiki.yaml").read_text(encoding="utf-8"))
    settings["personal_wiki"] = {"allow_unconfigured_fixture": True}
    (wiki / "interviewwiki.yaml").write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")
    shutil.copytree(INTERVIEWWIKI_ROOT / "schemas", wiki / "schemas")
    shutil.copytree(INTERVIEWWIKI_ROOT / "templates", wiki / "templates")
    (wiki / "PersonalWiki/wiki").mkdir(parents=True)
    (wiki / "PersonalWiki/raw/notes").mkdir(parents=True)
    (wiki / "PersonalWiki/raw/_catalog").mkdir(parents=True)
    source = wiki / "PersonalWiki/raw/notes/candidate-source.md"
    source.write_text("Led a delivery that improved throughput by 25 percent.\n", encoding="utf-8")
    digest = sha256_file(source)
    record = {
        "id": "src-candidate-fixture",
        "path": "raw/notes/candidate-source.md",
        "media_type": "text/markdown",
        "title": "Candidate fixture",
        "added_at": "2026-01-01T00:00:00Z",
        "content_hash": digest,
        "state": "ingested",
    }
    (wiki / "PersonalWiki/raw/_catalog/src-candidate-fixture.yaml").write_text(
        yaml.safe_dump(record, sort_keys=False), encoding="utf-8"
    )
    (wiki / "PersonalWiki/wiki/candidate.md").write_text(
        "---\n"
        "type: Entity\n"
        "title: Fictional Candidate\n"
        "sources:\n"
        "  - id: src-candidate-fixture\n"
        f"    content_hash: {digest}\n"
        "candidate_facts:\n"
        "  - fact_id: fact-delivery-improvement\n"
        "    kind: achievement\n"
        "    statement: Led a delivery that improved throughput by 25 percent.\n"
        "    source_ids: [src-candidate-fixture]\n"
        "    confidence: confirmed\n"
        "---\n\n# Fictional Candidate\n",
        encoding="utf-8",
    )
    return wiki


def test_preflight_without_local_wiki_environment_does_not_write(tmp_path: Path):
    root = tmp_path / "sim"
    wiki = root / "InterviewWiki"
    wiki.mkdir(parents=True)
    (wiki / "interviewwiki.yaml").write_text(
        "version: 1\npaths:\n  job_descriptions: JobDescriptions\n  personal_wiki: PersonalWiki\n"
        "  output: Output\n  runtime: .interviewwiki\n  resume_template: templates/resume/method-v1\n",
        encoding="utf-8",
    )
    personal = wiki / "PersonalWiki"
    personal.mkdir()
    (personal / "pyproject.toml").write_text("[project]\nname='fixture'\n", encoding="utf-8")
    opportunity = wiki / "JobDescriptions/acme/engineer"
    opportunity.mkdir(parents=True)
    (opportunity / "opportunity.yaml").write_text(
        "version: 1\ncompany: Acme\ncompany_slug: acme\nrole: Engineer\n"
        "opportunity_slug: engineer\nstatus: registered\n",
        encoding="utf-8",
    )
    before = sorted(str(path.relative_to(wiki)) for path in wiki.rglob("*") if path.is_file())
    job = WikiAdapter(wiki).inspect("acme/engineer")
    after = sorted(str(path.relative_to(wiki)) for path in wiki.rglob("*") if path.is_file())
    assert not job.ready
    assert any("PersonalWiki" in reason for reason in job.reasons)
    assert before == after


def test_package_artifact_inventory_excludes_only_simulations(tmp_path: Path):
    output = tmp_path / "Output"
    (output / "Reports").mkdir(parents=True)
    (output / "Evidence").mkdir()
    (output / "Simulations/run-a").mkdir(parents=True)
    (output / "Reports/run-manifest.json").write_text("{}")
    (output / "Simulations/run-a/report.md").write_text("report")
    (output / "Evidence/requirements.json").write_text("{}")
    (output / "Evidence/unexpected.txt").write_text("unexpected")
    actual = {item.relative_to(output).as_posix() for item in iter_preparation_artifacts(output)}
    assert actual == {"Evidence/requirements.json", "Evidence/unexpected.txt"}


def test_inspect_corrupted_manifest_and_updated_migration_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    wiki = _make_minimal_wiki(tmp_path)
    service = InterviewWikiService(wiki)
    service.initialize()
    ref = service.opportunity_create("Acme Corp", "Platform Engineer")

    # Stale candidate facts should mention `interviewwiki candidate migrate`
    monkeypatch.setattr(
        simulator_wiki,
        "candidate_status",
        lambda config, allow_uv=False: {
            "personal_wiki": {"strict_lint": "passed"},
            "current": False,
        },
    )
    stale = WikiAdapter(wiki).inspect(ref)
    assert not stale.ready
    assert any("interviewwiki candidate migrate" in reason for reason in stale.reasons)

    # Corrupted run-manifest.json should return ready=False without raising JSONDecodeError
    manifest_path = wiki / f"Output/{ref}/Reports/run-manifest.json"
    manifest_path.write_text("{corrupt-json", encoding="utf-8")
    monkeypatch.setattr(
        simulator_wiki,
        "candidate_status",
        lambda config, allow_uv=False: {
            "personal_wiki": {"strict_lint": "passed"},
            "current": True,
        },
    )
    corrupted = WikiAdapter(wiki).inspect(ref)
    assert not corrupted.ready
    assert any("unreadable or invalid JSON" in reason for reason in corrupted.reasons)


def test_inspect_rejects_symlinked_manifest_and_opportunity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    wiki = _make_minimal_wiki(tmp_path)
    service = InterviewWikiService(wiki)
    service.initialize()
    ref = service.opportunity_create("Acme Corp", "Platform Engineer")
    monkeypatch.setattr(
        simulator_wiki,
        "candidate_status",
        lambda config, allow_uv=False: {
            "personal_wiki": {"strict_lint": "passed"},
            "current": True,
        },
    )
    outside = tmp_path / "outside.json"
    outside.write_text(
        json.dumps({"task_kind": "full-package", "completed_at": "2026-01-01T00:00:00Z"}), encoding="utf-8"
    )
    manifest_path = wiki / f"Output/{ref}/Reports/run-manifest.json"
    manifest_path.symlink_to(outside)

    with pytest.raises(ValueError, match="Symbolic links"):
        WikiAdapter(wiki).inspect(ref)


def test_list_opportunities_computes_candidate_status_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    wiki = _make_minimal_wiki(tmp_path)
    service = InterviewWikiService(wiki)
    service.initialize()
    service.opportunity_create("Acme Corp", "Platform Engineer")
    service.opportunity_create("Beta Corp", "Backend Engineer")

    calls = 0

    def fake_status(config, allow_uv=False):
        nonlocal calls
        calls += 1
        return {"personal_wiki": {"strict_lint": "passed"}, "current": False}

    monkeypatch.setattr(simulator_wiki, "candidate_status", fake_status)
    opportunities = WikiAdapter(wiki).list_opportunities()
    assert len(opportunities) == 2
    assert calls == 1


def test_simulator_snapshot_reads_valid_package_without_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "interviewwiki_test_conftest", INTERVIEWWIKI_ROOT / "tests/conftest.py"
    )
    assert spec is not None and spec.loader is not None
    conftest_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conftest_mod)
    populate_valid_artifacts = conftest_mod.populate_valid_artifacts
    from interviewwiki.config import Config

    wiki = _make_minimal_wiki(tmp_path)
    # Add second fact expected by populate_valid_artifacts
    source = wiki / "PersonalWiki/raw/notes/candidate-source.md"
    source.write_text(
        "Fictional fixture: led a delivery that improved throughput by 25 percent.\n"
        "Fictional fixture: uses Python for data tooling.\n",
        encoding="utf-8",
    )
    digest = sha256_file(source)
    record = {
        "id": "src-candidate-fixture",
        "path": "raw/notes/candidate-source.md",
        "media_type": "text/markdown",
        "title": "Candidate fixture",
        "added_at": "2026-01-01T00:00:00Z",
        "content_hash": digest,
        "state": "ingested",
    }
    (wiki / "PersonalWiki/raw/_catalog/src-candidate-fixture.yaml").write_text(
        yaml.safe_dump(record, sort_keys=False), encoding="utf-8"
    )
    (wiki / "PersonalWiki/wiki/candidate.md").write_text(
        "---\n"
        "type: Entity\n"
        "title: Fictional Candidate\n"
        "sources:\n"
        "  - id: src-candidate-fixture\n"
        f"    content_hash: {digest}\n"
        "candidate_facts:\n"
        "  - fact_id: fact-delivery-improvement\n"
        "    kind: achievement\n"
        "    statement: Led a delivery that improved throughput by 25 percent.\n"
        "    source_ids: [src-candidate-fixture]\n"
        "    confidence: confirmed\n"
        "  - fact_id: fact-python-tooling\n"
        "    kind: skill\n"
        "    statement: Uses Python for data tooling.\n"
        "    source_ids: [src-candidate-fixture]\n"
        "    confidence: confirmed\n"
        "---\n\n# Fictional Candidate\n",
        encoding="utf-8",
    )

    service = InterviewWikiService(wiki)
    service.initialize()
    ref = service.opportunity_create("Example Company", "Platform Engineer")
    (wiki / f"JobDescriptions/{ref}/sources/job.md").write_text(
        "# Platform Engineer\n\nBuild reliable services using Python and communicate delivery outcomes.\n",
        encoding="utf-8",
    )
    service.run_prepare(ref)
    populate_valid_artifacts(Config.load(wiki), ref)
    # Populate all PII contact fields on disk to verify Snapshot v2 strips 100% of them
    resume_path = wiki / f"Output/{ref}/Evidence/resume-content.json"
    resume_data = json.loads(resume_path.read_text(encoding="utf-8"))
    resume_data["candidate"].update(
        {
            "email": "private@example.test",
            "phone": "+81-90-1234-5678",
            "website": "https://example.test/candidate",
            "linkedin": "https://linkedin.com/in/candidate",
            "youtube": "https://youtube.com/@candidate",
            "location": "Tokyo, Japan",
        }
    )
    resume_path.write_text(json.dumps(resume_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    service.resume_render(ref)
    service.manifest_finalize(ref)
    assert service.run_validate(ref, strict=True)["valid"]

    monkeypatch.setattr(
        simulator_wiki,
        "candidate_status",
        lambda config, allow_uv=False: {"personal_wiki": {"strict_lint": "passed"}, "current": True},
    )
    before = {
        path.relative_to(wiki).as_posix(): sha256_file(path) for path in wiki.rglob("*") if path.is_file()
    }
    adapter = WikiAdapter(wiki)
    assert adapter.inspect(ref).ready
    snapshot = adapter.snapshot(ref)
    after = {
        path.relative_to(wiki).as_posix(): sha256_file(path) for path in wiki.rglob("*") if path.is_file()
    }
    assert snapshot["snapshot_version"] == 2
    assert snapshot["reference"] == ref
    assert snapshot["inputs"]["candidate"]["facts"]
    assert "resume_content" in snapshot["inputs"]
    assert "claim_ledger" in snapshot["inputs"]
    assert snapshot["hashes"]["resume_content"] == sha256_file(resume_path)
    assert snapshot["hashes"]["claim_ledger"] == sha256_file(
        wiki / f"Output/{ref}/Evidence/claim-ledger.json"
    )
    candidate_section = snapshot["inputs"]["resume_content"]["candidate"]
    for pii_field in ("email", "phone", "website", "linkedin", "youtube", "photo"):
        assert pii_field not in candidate_section
    assert candidate_section["location"] == "Tokyo, Japan"
    assert "private@example.test" not in json.dumps(snapshot)
    assert "+81-90-1234-5678" not in json.dumps(snapshot)
    assert before == after


def test_strip_resume_pii_removes_all_contact_and_photo_fields():
    raw = {
        "schema_version": 2,
        "candidate": {
            "email": "a@example.test",
            "phone": "123-456",
            "website": "https://a.test",
            "linkedin": "https://linkedin.com/in/a",
            "youtube": "https://youtube.com/@a",
            "photo": "assets/profile.png",
            "location": "Tokyo",
            "consent_to_publish": True,
        },
        "locales": {"en": {}, "ja": {}},
    }
    cleaned = simulator_wiki._strip_resume_pii(raw)
    assert cleaned["candidate"] == {"location": "Tokyo", "consent_to_publish": True}
    # Original dict is not mutated
    assert raw["candidate"]["email"] == "a@example.test"

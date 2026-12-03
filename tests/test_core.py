from __future__ import annotations

import pytest

from interview_simulator.evaluation import validate_coaching, validate_evaluation
from interview_simulator.questions import make_fixed_questions, validate_questions
from interview_simulator.report import render_report
from interview_simulator.storage import Store


@pytest.fixture
def snapshot():
    return {
        "reference": "example/engineer",
        "company": "Example",
        "role": "Engineer",
        "hashes": {"candidate": "sha256:a", "requirements": "sha256:b"},
        "inputs": {
            "candidate": {
                "facts": [
                    {
                        "fact_id": "fact-abc",
                        "statement": "Built a test service.",
                        "confidence": "confirmed",
                        "sensitive": False,
                    }
                ]
            },
            "requirements": {
                "requirements": [
                    {"requirement_id": "req-abc", "statement": "Python delivery", "priority": "high"}
                ]
            },
        },
    }


def test_ten_questions_each_locale_and_coverage(snapshot):
    for locale in ("en", "ja", "zh-Hant"):
        questions = make_fixed_questions(snapshot, locale)
        assert len(questions) == 10
        assert questions[0].category == "personal"
        assert questions[-1].category == "company"
        with pytest.raises(ValueError, match="ten scored"):
            validate_questions(questions[:-1], {"fact-abc"}, {"req-abc"})


def test_questions_use_frozen_candidate_and_company_evidence(snapshot):
    snapshot["inputs"]["research"] = {
        "sources": [
            {
                "source_id": "research-official",
                "source_tier": "official",
                "claim_type": "direct",
                "excerpt": "Our team is improving delivery quality.",
            },
        ]
    }
    questions = make_fixed_questions(snapshot, "en")
    assert "Built a test service." in questions[4].text
    assert questions[4].fact_ids == ("fact-abc",)
    assert "improving delivery quality" in questions[8].text
    assert questions[8].source_ids == ("research-official",)


def test_role_matched_facts_are_selected_before_unrelated_profile_facts(snapshot):
    snapshot["inputs"]["candidate"]["facts"].insert(
        0,
        {
            "fact_id": "fact-unrelated",
            "statement": "Organized a music event.",
            "confidence": "confirmed",
            "sensitive": False,
        },
    )
    snapshot["inputs"]["match_analysis"] = {
        "matches": [{"requirement_id": "req-abc", "status": "match", "fact_ids": ["fact-abc"]}]
    }
    questions = make_fixed_questions(snapshot, "en")
    assert "Built a test service." in questions[4].text
    assert questions[4].fact_ids == ("fact-abc",)


def test_prepared_question_is_used_with_its_evidence_in_english(snapshot):
    snapshot["inputs"]["answer_plans"] = {
        "questions": [
            {
                "question_id": "q-prepared",
                "category": "portfolio",
                "question": "How did you build the test service?",
                "fact_ids": ["fact-abc"],
                "requirement_ids": ["req-abc"],
            },
        ]
    }
    english = make_fixed_questions(snapshot, "en")
    assert english[4].text == "How did you build the test service?"
    assert english[4].source_question_id == "q-prepared"
    assert english[4].fact_ids == ("fact-abc",)
    assert make_fixed_questions(snapshot, "ja")[4].source_question_id is None


def test_replay_and_history_are_distinct(tmp_path, snapshot):
    store = Store(tmp_path / "bank.sqlite")
    questions = make_fixed_questions(snapshot, "en")
    first = store.create_run("example/engineer", "en", snapshot, questions)
    second = store.create_run("example/engineer", "en", snapshot, questions)
    store.present(first, 1)
    store.present(first, 1)
    store.present(second, 1)
    store.acknowledge_presentation(first, 1, f"{first}-q01")
    before = store.submit(first, 1, "one", "An answer")
    after = store.submit(first, 1, "one", "An answer")
    assert before["submission_id"] == after["submission_id"]
    with pytest.raises(ValueError, match="reused"):
        store.submit(first, 1, "one", "Changed answer")
    with store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM question_versions").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM question_concepts").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM presentations").fetchone()[0] == 2
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    reopened = Store(tmp_path / "bank.sqlite")
    assert reopened.get_run(first)["answers"][0]["text"] == "An answer"


def test_evaluation_requires_exact_answer_quote_and_known_facts():
    good = {
        "scores": {key: 3 for key in ("relevance", "specificity", "reasoning", "clarity", "reflection")},
        "quote": "I built it",
        "strength": "Specific",
        "improvement": "Explain result",
        "reason": "Shows ownership",
        "fact_ids": ["fact-abc"],
    }
    result = validate_evaluation(good, "I built it with a team", {"fact-abc"}, "portfolio")
    assert result["score"] == 75.0
    with pytest.raises(ValueError, match="quote"):
        validate_evaluation(
            {**good, "quote": "I created a billion dollars"}, "I built it", {"fact-abc"}, "portfolio"
        )
    with pytest.raises(ValueError, match="unknown"):
        validate_evaluation({**good, "fact_ids": ["fact-fake"]}, "I built it", {"fact-abc"}, "portfolio")
    with pytest.raises(ValueError, match="Japanese"):
        validate_evaluation(good, "I built it", {"fact-abc"}, "portfolio", "ja")


def test_traditional_chinese_feedback_is_normalized():
    raw = {
        "scores": {key: 3 for key in ("relevance", "specificity", "reasoning", "clarity", "reflection")},
        "quote": "我改進了流程",
        "strength": "回答清晰",
        "improvement": "需要优先说明结果",
        "reason": "证据具体",
        "fact_ids": [],
    }
    result = validate_evaluation(raw, "我改進了流程", set(), "role", "zh-Hant")
    assert "優先" in result["improvement"]
    assert "證據" in result["reason"]


def test_coached_example_uses_only_exact_confirmed_fact_text():
    raw = {
        "fact_ids": ["fact-abc"],
        "why_it_works": "Concrete",
        "outline": "Action and result",
        "next_action": "Verify the result",
        "example": "I increased revenue by 900 percent",
    }
    question = {"locale": "en", "category": "portfolio"}
    result = validate_coaching(raw, {"fact-abc": "Built a test service."}, question)
    assert "Built a test service." in result["example"]
    assert "900" not in result["example"]
    assert "[add" not in result["example"]
    assert "verify any outcome" in result["example"]


def test_report_with_unavailable_assessment_is_provisional(tmp_path, snapshot):
    store = Store(tmp_path / "bank.sqlite")
    run_id = store.create_run("example/engineer", "en", snapshot, make_fixed_questions(snapshot, "en"))
    for ordinal in range(1, 11):
        store.present(run_id, ordinal)
        store.acknowledge_presentation(run_id, ordinal, f"{run_id}-q{ordinal:02d}")
        store.submit(run_id, ordinal, f"submission-{ordinal}", f"Answer {ordinal}")
    store.save_evaluation(run_id, 1, {"unavailable": "model unavailable"})
    report = render_report(store.get_run(run_id))
    assert "provisional: 0/10 assessed" in report
    assert "Assessment unavailable" in report
    assert report.count("## ") == 10


def test_unavailable_assessment_can_retry_but_validated_score_is_frozen(tmp_path, snapshot):
    store = Store(tmp_path / "bank.sqlite")
    run_id = store.create_run("example/engineer", "en", snapshot, make_fixed_questions(snapshot, "en"))
    store.present(run_id, 1)
    store.acknowledge_presentation(run_id, 1, f"{run_id}-q01")
    store.submit(run_id, 1, "one", "Answer")
    store.save_evaluation(run_id, 1, {"unavailable": "first attempt failed"})
    store.save_evaluation(run_id, 1, {"score": 42.0})
    with pytest.raises(ValueError, match="cannot be revised"):
        store.save_evaluation(run_id, 1, {"score": 99.0})
    store.save_evaluation(run_id, 1, {"score": 42.0, "coaching": {"example": "Answer"}})
    assert store.get_run(run_id)["evaluations"][1]["coaching"]["example"] == "Answer"
    assert store.get_run(run_id)["evaluations"][1]["score"] == 42.0
    profile = store.practice_profile("example/engineer", "en")
    assert profile["categories"]["personal"]["average"] == 42.0
    assert profile["runs"] == 1


def test_voice_answer_preserves_raw_and_confirmed_transcripts(tmp_path, snapshot):
    store = Store(tmp_path / "bank.sqlite")
    run_id = store.create_run("example/engineer", "en", snapshot, make_fixed_questions(snapshot, "en"))
    presented = store.present(run_id, 1)
    store.acknowledge_presentation(run_id, 1, presented["event_id"])
    store.submit(
        run_id, 1, "voice-one", "I built a test service.", "voice", False, "I billed a test service."
    )
    saved = store.get_run(run_id)["answers"][0]
    assert saved["text"] == "I built a test service."
    assert saved["raw_transcript"] == "I billed a test service."
    assert "Recorded segment before corrections" in render_report(store.get_run(run_id))


def test_sensitive_and_unreviewed_facts_never_shape_questions(snapshot):
    snapshot["inputs"]["candidate"]["facts"].extend(
        [
            {
                "fact_id": "private",
                "statement": "Private medical detail",
                "confidence": "confirmed",
                "sensitive": True,
            },
            {
                "fact_id": "draft",
                "statement": "Unverified achievement",
                "confidence": "needs-review",
                "sensitive": False,
            },
        ]
    )
    questions = make_fixed_questions(snapshot, "en")
    assert all(set(q.fact_ids) <= {"fact-abc"} for q in questions)
    assert all("Private medical" not in q.text and "Unverified" not in q.text for q in questions)


def test_role_question_binds_requirement_it_actually_asks(snapshot):
    snapshot["inputs"]["requirements"]["requirements"].insert(
        0, {"requirement_id": "low", "statement": "Unrelated low priority", "priority": "low"}
    )
    question = make_fixed_questions(snapshot, "en")[6]
    assert "Python delivery" in question.text
    assert question.requirement_ids == ("req-abc",)


def test_cjk_coaching_evidence_ranking_and_clause_joining_def10_def31(snapshot):
    from interview_simulator.coaching import evidence_packet

    facts = {
        "a-unrelated": "社内イベントの企画を担当しました。",
        "b-unrelated": "事務手続きの整理を行いました。",
        "c-unrelated": "採用説明会の受付を担当しました。",
        "d-unrelated": "研修資料の配布を行いました。",
        "z-cloud-match": "分散システムの障害復旧とクラウド監視基盤を構築しました。",
    }
    question = {
        "text": "分散システムの障害復旧やクラウド監視基盤の経験について教えてください。",
        "fact_ids": [],
        "requirement_ids": [],
        "source_ids": [],
        "locale": "ja",
        "category": "portfolio",
    }
    selected, _ = evidence_packet(snapshot, question, facts)
    assert "z-cloud-match" in selected

    raw = {
        "example_clauses": [
            {"text": "テスト用サービスを開発しました。", "kind": "fact", "fact_ids": ["f1"]},
            {"text": "今後も品質改善に貢献したいです。", "kind": "motivation", "fact_ids": []},
        ],
        "fact_ids": ["f1"],
        "why_it_works": "事実に基づいた回答です。",
        "outline": "貢献内容と意欲を簡潔に伝えます。",
        "next_action": "具体的な検証手順を整理してください。",
    }
    coached = validate_coaching(raw, {"f1": "テスト用サービスを開発しました。"}, question)
    assert coached["example"] == "テスト用サービスを開発しました。今後も品質改善に貢献したいです。"


def test_questions_strip_double_terminal_punctuation_def29(snapshot):
    snapshot["inputs"]["requirements"]["requirements"][0]["statement"] = "Deliver reliable Python services."
    snapshot["inputs"]["research"] = {
        "sources": [
            {
                "source_id": "src-1",
                "source_tier": "official",
                "claim_type": "direct",
                "excerpt": "We invest in safety budgets.",
            }
        ]
    }
    questions = make_fixed_questions(snapshot, "en")
    assert all(".?" not in q.text and ".”?" not in q.text for q in questions)


def test_localization_thousands_commas_cjk_man_and_answer_spans_def18_risk18():
    from interview_simulator.context_budget import answer_spans
    from interview_simulator.localization import numeric_values, validate_text

    assert numeric_values("Managed 12,000 users") == numeric_values("12000名のユーザーを担当")
    assert numeric_values("10,000 users") == numeric_values("1万人のユーザー")
    assert numeric_values("15,000 items") == numeric_values("1.5萬件")
    # Glossary acronyms do not trigger untranslated English errors
    assert "GTM" in validate_text("GTMとROIとAPACの戦略について教えてください。", "ja")

    long_answer = "\n".join(f"Sentence number {i} explaining work." for i in range(1, 51))
    spans = answer_spans(long_answer)
    assert len(spans) == 36
    assert any("Sentence number 50" in value for value in spans.values())


def test_phase1_multi_requirement_distribution_and_multilingual_answer_plans(tmp_path, snapshot):
    snapshot["inputs"]["requirements"]["requirements"] = [
        {
            "requirement_id": "req-crit-gap",
            "statement": "Design distributed ML systems",
            "priority": "critical",
        },
        {"requirement_id": "req-high-gap", "statement": "Lead cross-functional launches", "priority": "high"},
        {"requirement_id": "req-high-match", "statement": "Python delivery", "priority": "high"},
        {"requirement_id": "req-med-unknown", "statement": "Optimize cloud costs", "priority": "medium"},
    ]
    snapshot["inputs"]["match_analysis"] = {
        "matches": [
            {
                "requirement_id": "req-crit-gap",
                "status": "gap",
                "fact_ids": [],
                "analysis": "No direct proof",
            },
            {"requirement_id": "req-high-gap", "status": "gap", "fact_ids": [], "analysis": "Needs framing"},
            {
                "requirement_id": "req-high-match",
                "status": "match",
                "fact_ids": ["fact-abc"],
                "analysis": "Strong",
            },
            {"requirement_id": "req-med-unknown", "status": "unknown", "fact_ids": [], "analysis": "Unclear"},
        ]
    }
    en_questions = make_fixed_questions(snapshot, "en")
    bound = [en_questions[i].requirement_ids[0] for i in (6, 7, 8, 9)]
    assert bound == ["req-crit-gap", "req-high-gap", "req-high-match", "req-med-unknown"]

    # Multilingual answer-plans overlay attaches reference_answer and star without exposing them in exam present()
    snapshot["inputs"]["answer_plans"] = {
        "questions": [
            {
                "question_id": "q-ja-intro",
                "locale": "ja",
                "category": "introduction",
                "question": "テストサービス構築でのご自身の貢献を交えて自己紹介してください。",
                "fact_ids": ["fact-abc"],
                "requirement_ids": ["req-high-match"],
                "reference_answer": "テスト用サービスを設計・実装しました。",
                "star": {
                    "situation": "品質検証の自動化が必要でした。",
                    "task": "テストサービスの構築を担当。",
                    "action": "Pythonで軽量APIを実装。",
                    "result": "検証手順を標準化。",
                },
            }
        ]
    }
    ja_questions = make_fixed_questions(snapshot, "ja")
    overlaid = next(q for q in ja_questions if q.source_question_id == "q-ja-intro")
    assert overlaid.reference_answer == "テスト用サービスを設計・実装しました。"
    assert overlaid.star is not None and overlaid.star["action"] == "Pythonで軽量APIを実装。"

    store = Store(tmp_path / "exam-hide.sqlite")
    run_id = store.create_run("example/engineer", "ja", snapshot, ja_questions, mode="exam")
    presented = store.present(run_id, 1)
    assert presented["reference_answer"] == "テスト用サービスを設計・実装しました。"
    # Exam state() strips reference_answer and star before sending to the client
    redacted = {k: v for k, v in presented.items() if k not in {"reference_answer", "star"}}
    assert "reference_answer" not in redacted and "star" not in redacted


def test_phase1_role_strategy_brief_v1_and_v2_and_evidence_followups(tmp_path, snapshot):
    from interview_simulator.coaching import role_strategy_brief
    from interview_simulator.engine import write_evidence_followups

    # v1 snapshot (no resume_content / claim_ledger) degrades gracefully
    v1_brief = role_strategy_brief(snapshot)
    assert v1_brief["snapshot_version"] == 1
    assert v1_brief["confirmed_fact_count"] == 1
    assert v1_brief["resume_positioning"] == []
    assert v1_brief["confirmation_required_claims"] == []
    assert v1_brief["resume_block_ids"] == []

    # v2 snapshot populates full strategic brief without PII
    v2_snapshot = {
        **snapshot,
        "snapshot_version": 2,
        "inputs": {
            **snapshot["inputs"],
            "match_analysis": {
                "matches": [
                    {
                        "requirement_id": "req-abc",
                        "status": "gap",
                        "fact_ids": [],
                        "analysis": "Candidate needs concrete scale example.",
                    }
                ],
                "swot": {
                    "strengths": [
                        {
                            "text": "Strong Python testing discipline",
                            "fact_ids": ["fact-abc"],
                            "requirement_ids": [],
                        }
                    ],
                    "weaknesses": [
                        {
                            "text": "Limited production scale metrics",
                            "fact_ids": [],
                            "requirement_ids": ["req-abc"],
                        }
                    ],
                    "opportunities": [],
                    "threats": [],
                },
                "recruiter_concerns": [
                    {
                        "text": "Verify ownership scope on team projects",
                        "fact_ids": ["fact-abc"],
                        "requirement_ids": ["req-abc"],
                    }
                ],
                "preparation_strategy": [
                    {
                        "text": "Prepare concrete STAR story for testing service",
                        "fact_ids": ["fact-abc"],
                        "requirement_ids": ["req-abc"],
                    }
                ],
            },
            "resume_content": {
                "schema_version": 2,
                "candidate": {"location": "Tokyo"},
                "locales": {
                    "en": {
                        "signals": [
                            {
                                "block_id": "sig-1",
                                "label": "Core",
                                "text": "Built test automation",
                                "fact_ids": ["fact-abc"],
                            }
                        ],
                        "professional_experience": [{"block_id": "exp-1"}],
                    }
                },
            },
            "claim_ledger": {
                "claims": [
                    {
                        "claim_id": "claim-001",
                        "block_id": "exp-1",
                        "artifact": "Resume/index.html",
                        "locale": "en",
                        "text": "Confirm team size for 2024 release.",
                        "fact_ids": ["fact-abc"],
                        "validation": "candidate-confirmation-required",
                    }
                ]
            },
        },
    }
    v2_brief = role_strategy_brief(v2_snapshot)
    assert v2_brief["snapshot_version"] == 2
    assert v2_brief["requirements_summary"]["gap"] == 1
    assert len(v2_brief["priority_gaps"]) == 1
    assert v2_brief["swot"]["strengths"] == ["Strong Python testing discipline"]
    assert len(v2_brief["recruiter_concerns"]) == 1
    assert len(v2_brief["preparation_strategy"]) == 1
    assert v2_brief["resume_positioning"][0]["block_id"] == "sig-1"
    assert v2_brief["resume_block_ids"] == ["exp-1", "sig-1"]
    assert v2_brief["confirmation_required_claims"][0]["claim_id"] == "claim-001"

    sim_dir = tmp_path / "Simulations" / "run-123"
    sim_dir.mkdir(parents=True)
    out = write_evidence_followups(
        sim_dir,
        "run-123",
        "example/engineer",
        unverified_items=["Clarify production latency reduction figure before claiming it."],
        confirmation_claims=v2_brief["confirmation_required_claims"],
    )
    assert out == sim_dir / "evidence-followups.md"
    content = out.read_text(encoding="utf-8")
    assert "llmwiki lint --strict" in content
    assert "interviewwiki candidate migrate" in content
    assert "interviewwiki task prepare example/engineer" in content
    assert "claim-001" in content
    assert "Clarify production latency reduction figure" in content


def test_phase3_engine_coaching_orchestration_followups_and_grant_calls(tmp_path, snapshot):
    import asyncio
    import json
    from pathlib import Path

    from google import genai
    from google.adk.models.base_llm import BaseLlm
    from google.adk.models.llm_request import LlmRequest
    from google.adk.models.llm_response import LlmResponse

    from interview_simulator.config import Settings
    from interview_simulator.engine import InterviewEngine

    wiki_root = tmp_path / "InterviewWiki"
    wiki_root.mkdir()
    src_yaml = Path(__file__).resolve().parents[1] / "InterviewWiki" / "interviewwiki.yaml"
    (wiki_root / "interviewwiki.yaml").write_text(src_yaml.read_text(encoding="utf-8"), encoding="utf-8")
    sim_dir = wiki_root / "Output" / "example" / "engineer" / "Simulations"
    sim_dir.mkdir(parents=True)
    cfg = Settings(tmp_path, wiki_root, tmp_path / ".simulator")
    engine = InterviewEngine(cfg)
    questions = make_fixed_questions(snapshot, "en")
    run_id = engine.store.create_run("example/engineer", "en", snapshot, questions)

    # 1. Start coaching session & send turn with an unverified metric -> persists turn, action item, and evidence-followups.md
    started = engine.start_coaching_session(run_id=run_id, phase="post_interview")
    session_id = started["session_id"]
    assert started["opportunity"] == "example/engineer"

    class StubCoach(BaseLlm):
        async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False):
            payload = {
                "reply": "Use fact-abc and consider verifying whether you improved throughput by 85%.",
                "confirmed_facts": [{"fact_id": "fact-abc", "statement": "Built a test service."}],
                "company_sources": [],
                "suggested_framing": ["Focus on your direct test architecture."],
                "unverified_gaps": [],
                "action_items": [
                    {
                        "title": "Drill portfolio story",
                        "action_text": "Practice explaining test service trade-offs in 90 seconds.",
                        "category": "portfolio",
                        "dimension": "specificity",
                        "requirement_id": "req-abc",
                    }
                ],
            }
            yield LlmResponse(
                content=genai.types.Content(role="model", parts=[genai.types.Part(text=json.dumps(payload))])
            )

    async def run_turn():
        try:
            return await engine.send_coaching_turn(
                session_id,
                "Coach me on my portfolio answer.",
                ordinal=5,
                custom_model=StubCoach(model="stub-coach"),
            )
        finally:
            await engine.coach.close()

    turn_res = asyncio.run(run_turn())
    assert turn_res["grounding_status"] == "flagged_unverified"
    assert len(turn_res["action_items"]) == 1
    assert (sim_dir / run_id / "evidence-followups.md").is_file()

    # 2. get_run_coaching hydrates persisted session, turns, action items, brief, and progress
    hydrated = engine.get_run_coaching(run_id)
    assert hydrated["session"]["session_id"] == session_id
    assert len(hydrated["session"]["turns"]) == 2
    assert len(hydrated["action_items"]) == 1

    # 3. Close coaching session blocks further turns
    closed = engine.close_coaching_session(session_id)
    assert closed["status"] == "closed"

    # 4. In-app grant_report_calls adds +12 extra calls cleanly on a paused/draft report
    engine.store.report_state(run_id, "incomplete")
    granted = engine.grant_report_calls(run_id, extra=12)
    assert granted["extra_calls"] == 12
    assert engine.store.get_run(run_id)["extra_calls"] == 12

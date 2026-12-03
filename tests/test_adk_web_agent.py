from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from google import genai
from google.adk import Runner, Workflow
from google.adk.sessions import InMemorySessionService
from test_interview_flow import make_engine

from interview_simulator.coach_tools import COACH_TOOL_NAMES, build_coach_tools, build_coach_toolset

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from interview_practice import agent


def test_real_adk_chat_routes_job_choice_and_ten_answers(monkeypatch, tmp_path):
    practice = make_engine(tmp_path)
    monkeypatch.setattr(agent, "_engine", practice)
    monkeypatch.setattr(practice.wiki, "list_opportunities", list, raising=False)

    async def exercise():
        service = InMemorySessionService()
        await service.create_session(app_name="interview_practice", user_id="local", session_id="chat")
        runner = Runner(agent=agent.root_agent, app_name="interview_practice", session_service=service)

        async def say(message):
            events = [
                event
                async for event in runner.run_async(
                    user_id="local",
                    session_id="chat",
                    new_message=genai.types.Content(role="user", parts=[genai.types.Part(text=message)]),
                )
            ]
            return "\n".join(
                part.text or "" for event in events if event.content for part in event.content.parts
            )

        assert "Ready opportunities" in await say("jobs")
        assert "1/10" in await say("start example/engineer en")
        for number in range(1, 11):
            response = await say(f"Answer {number}")
            assert f"{number + 1}/10" in response if number < 10 else "interview is complete" in response
        saved_session = await service.get_session(
            app_name="interview_practice", user_id="local", session_id="chat"
        )
        assert len(practice.store.get_run(saved_session.state["interview_run_id"])["answers"]) == 10
        assert "Report generation started" in await say("report")

    asyncio.run(exercise())


def test_adk_chat_keeps_its_run_when_another_chat_starts(monkeypatch, tmp_path):
    practice = make_engine(tmp_path)
    monkeypatch.setattr(agent, "_engine", practice)

    async def exercise():
        first = await practice.start("example/engineer", "en")
        for number in range(1, 11):
            practice.store.acknowledge_presentation(first["run_id"], number, first["question"]["event_id"])
            first = await practice.submit(
                first["run_id"], number, f"First answer {number}", f"first-{number}"
            )
        old_run = first["run_id"]
        await practice.start("example/engineer", "en")
        service = InMemorySessionService()
        await service.create_session(
            app_name="interview_practice",
            user_id="local",
            session_id="old-chat",
            state={"interview_run_id": old_run},
        )
        runner = Runner(agent=agent.root_agent, app_name="interview_practice", session_service=service)
        events = [
            event
            async for event in runner.run_async(
                user_id="local",
                session_id="old-chat",
                new_message=genai.types.Content(role="user", parts=[genai.types.Part(text="review")]),
            )
        ]
        assert any(
            "First answer 1" in (part.text or "")
            for event in events
            if event.content
            for part in event.content.parts or []
        )
        saved = await service.get_session(
            app_name="interview_practice", user_id="local", session_id="old-chat"
        )
        assert saved.state["interview_run_id"] == old_run

    asyncio.run(exercise())


def test_new_adk_chat_requires_explicit_selection_and_cannot_resume_cancelled(monkeypatch, tmp_path):
    practice = make_engine(tmp_path)
    monkeypatch.setattr(agent, "_engine", practice)
    monkeypatch.setattr(practice.wiki, "list_opportunities", list, raising=False)

    async def exercise():
        old = await practice.start("example/engineer", "en")
        await practice.action(old["run_id"], "cancel", old["revision"])
        service = InMemorySessionService()
        await service.create_session(app_name="interview_practice", user_id="local", session_id="fresh")
        runner = Runner(agent=agent.root_agent, app_name="interview_practice", session_service=service)

        async def say(text):
            events = [
                e
                async for e in runner.run_async(
                    user_id="local",
                    session_id="fresh",
                    new_message=genai.types.Content(role="user", parts=[genai.types.Part(text=text)]),
                )
            ]
            return "\n".join(p.text or "" for e in events if e.content for p in e.content.parts or [])

        assert "cannot be resumed" in await say("resume " + old["run_id"])
        saved = await service.get_session(app_name="interview_practice", user_id="local", session_id="fresh")
        assert not saved.state.get("interview_run_id")
        assert "No active interview" in await say("My unrelated answer")
        assert not practice.store.get_run(old["run_id"])["answers"]

    asyncio.run(exercise())


def test_root_agent_is_adk_workflow_and_sanitizes_errors(monkeypatch, tmp_path):
    assert isinstance(agent.root_agent, Workflow)
    practice = make_engine(tmp_path)
    monkeypatch.setattr(agent, "_engine", practice)

    async def broken_reply(_message: str, _run_id: str | None = None) -> str:
        raise RuntimeError("sensitive /Users/alice/secret-token-12345")

    monkeypatch.setattr(agent, "reply", broken_reply)

    async def exercise():
        service = InMemorySessionService()
        await service.create_session(app_name="interview_practice", user_id="local", session_id="err")
        runner = Runner(agent=agent.root_agent, app_name="interview_practice", session_service=service)
        events = [
            event
            async for event in runner.run_async(
                user_id="local",
                session_id="err",
                new_message=genai.types.Content(role="user", parts=[genai.types.Part(text="jobs")]),
            )
        ]
        text = "\n".join(
            part.text or "" for event in events if event.content for part in event.content.parts or []
        )
        assert "Could not continue:" in text
        assert "secret-token-12345" not in text

    asyncio.run(exercise())


def test_coach_tools_enforce_privacy_and_read_only_access(tmp_path):
    practice = make_engine(tmp_path)
    snapshot = {
        "snapshot_version": 2,
        "reference": "example/engineer",
        "company": "Example Corp",
        "role": "Staff Engineer",
        "inputs": {
            "candidate": {
                "facts": [
                    {
                        "fact_id": "fact-python-ok",
                        "kind": "achievement",
                        "statement": "Built Python services reducing p99 latency by 30%.",
                        "confidence": "confirmed",
                        "sensitive": False,
                        "qualifiers": {"year": "2025"},
                    },
                    {
                        "fact_id": "fact-ja-cjk",
                        "kind": "project",
                        "statement": "大規模分散システムの信頼性を向上させました。",
                        "confidence": "confirmed",
                        "sensitive": False,
                        "qualifiers": {},
                    },
                    {
                        "fact_id": "fact-sensitive-leak",
                        "kind": "achievement",
                        "statement": "Confidential Python salary negotiation detail.",
                        "confidence": "confirmed",
                        "sensitive": True,
                        "qualifiers": {},
                    },
                    {
                        "fact_id": "fact-unconfirmed-draft",
                        "kind": "achievement",
                        "statement": "Unverified Python claim.",
                        "confidence": "needs-review",
                        "sensitive": False,
                        "qualifiers": {},
                    },
                ]
            },
            "requirements": {
                "requirements": [
                    {
                        "requirement_id": "req-scale",
                        "category": "required",
                        "priority": "critical",
                        "statement": "Operate distributed systems at scale.",
                    }
                ]
            },
            "match_analysis": {
                "matches": [
                    {
                        "requirement_id": "req-scale",
                        "status": "partial",
                        "fact_ids": ["fact-python-ok"],
                        "analysis": "Strong service latency work; need multi-region example.",
                    }
                ],
                "swot": {
                    "strengths": [
                        {
                            "text": "Latency tuning",
                            "fact_ids": ["fact-python-ok"],
                            "requirement_ids": ["req-scale"],
                        }
                    ],
                    "weaknesses": [],
                    "opportunities": [],
                    "threats": [],
                },
                "recruiter_concerns": [
                    {"text": "Multi-region scale depth", "fact_ids": [], "requirement_ids": ["req-scale"]}
                ],
                "preparation_strategy": [
                    {
                        "text": "Prepare STAR story for p99 latency",
                        "fact_ids": ["fact-python-ok"],
                        "requirement_ids": ["req-scale"],
                    }
                ],
            },
            "research": {
                "sources": [
                    {
                        "source_id": "research-official",
                        "title": "Example Engineering Blog",
                        "publisher": "Example Corp",
                        "source_tier": "official",
                        "claim_type": "direct",
                        "published_at": "2026-01-10",
                        "excerpt": "Example Corp runs multi-region Python inference pipelines.",
                        "url": "https://example.test/blog",
                    }
                ]
            },
            "answer_plans": {
                "questions": [
                    {
                        "question_id": "q-1",
                        "reference_answer": "Describe p99 latency reduction.",
                        "star": {
                            "situation": "High p99 latency",
                            "task": "Reduce p99",
                            "action": "Profiled and cached",
                            "result": "Reduced p99 by 30%",
                        },
                    }
                ]
            },
            "resume_content": {
                "locales": {
                    "en": {
                        "self_introduction": [
                            {"block_id": "intro-1", "text": "Python engineer", "fact_ids": ["fact-python-ok"]}
                        ]
                    }
                }
            },
            "claim_ledger": {
                "claims": [
                    {
                        "claim_id": "claim-q-1",
                        "block_id": "q-1",
                        "artifact": "Interview/interview-q-and-a.md",
                        "text": "Confirm exact p99 baseline.",
                        "fact_ids": ["fact-python-ok"],
                        "validation": "candidate-confirmation-required",
                    }
                ]
            },
        },
    }

    async def setup_run() -> str:
        started = await practice.start("example/engineer", "en")
        practice.store.acknowledge_presentation(started["run_id"], 1, started["question"]["event_id"])
        await practice.submit(started["run_id"], 1, "I reduced p99 latency by 30%.", "sub-1")
        return started["run_id"]

    run_id = asyncio.run(setup_run())
    tools = build_coach_tools(snapshot, store=practice.store, opportunity="example/engineer", run_id=run_id)
    assert tuple(fn.__name__ for fn in tools) == COACH_TOOL_NAMES

    toolset = build_coach_toolset(
        snapshot, store=practice.store, opportunity="example/engineer", run_id=run_id
    )

    # 1. get_candidate_facts: excludes sensitive & unconfirmed, supports CJK bigrams
    en_facts = toolset.call("get_candidate_facts", {"query": "Python"})
    assert [f["fact_id"] for f in en_facts["facts"]] == ["fact-python-ok"]
    assert en_facts["total_confirmed"] == 2

    ja_facts = toolset.call("get_candidate_facts", {"query": "分散システム"})
    assert [f["fact_id"] for f in ja_facts["facts"]] == ["fact-ja-cjk"]

    # Requesting a sensitive/unconfirmed fact_id explicitly must still return empty
    blocked = toolset.call(
        "get_candidate_facts", {"fact_ids": ["fact-sensitive-leak", "fact-unconfirmed-draft"]}
    )
    assert blocked["facts"] == []

    # 2. get_role_gaps_and_swot
    swot = toolset.call("get_role_gaps_and_swot")
    assert swot["requirements_summary"]["partial"] == 1
    assert swot["gaps_and_partials"][0]["requirement_id"] == "req-scale"
    assert swot["resume_block_ids"] == ["intro-1"]
    assert len(swot["confirmation_required_claims"]) == 1

    # 3. get_company_research
    research = toolset.call("get_company_research", {"topic": "multi-region Python"})
    assert [s["source_id"] for s in research["sources"]] == ["research-official"]

    # 4. get_run_performance
    perf = toolset.call("get_run_performance", {"ordinal": 1})
    assert perf["available"] is True
    assert len(perf["items"]) == 1
    assert perf["items"][0]["answered"] is True
    assert "30%" in perf["items"][0]["answer_text"]

    # 5. get_longitudinal_history
    history = toolset.call("get_longitudinal_history")
    assert history["available"] is True
    assert history["opportunity"] == "example/engineer"
    assert len(history["recent_runs"]) == 1

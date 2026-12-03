from __future__ import annotations

import asyncio
import json
import os

os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"

import httpx
import pytest
from google import genai
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse

from interview_simulator.coach_runtime import (
    UNVERIFIED_TAG,
    CoachRuntime,
    compact_local_history,
    verify_coach_response,
)
from interview_simulator.coach_tools import COACH_TOOL_NAMES
from interview_simulator.config import Settings
from interview_simulator.errors import InputBudgetError
from interview_simulator.providers import Binding, ProviderError, ProviderService
from interview_simulator.providers.adk_model import CloudTextLlm


def _sample_snapshot() -> dict:
    return {
        "snapshot_version": 2,
        "reference": "acme/staff-ai",
        "company": "Acme Robotics",
        "role": "Staff AI Engineer",
        "hashes": {"candidate": "sha256:a", "requirements": "sha256:b"},
        "inputs": {
            "candidate": {
                "facts": [
                    {
                        "fact_id": "fact-python-api",
                        "kind": "project",
                        "statement": "Built a Python test service serving 20 internal engineers.",
                        "confidence": "confirmed",
                        "sensitive": False,
                    },
                    {
                        "fact_id": "fact-secret-health",
                        "kind": "personal",
                        "statement": "Sensitive medical record.",
                        "confidence": "confirmed",
                        "sensitive": True,
                    },
                    {
                        "fact_id": "fact-unconfirmed",
                        "kind": "project",
                        "statement": "Unconfirmed draft project.",
                        "confidence": "needs-review",
                        "sensitive": False,
                    },
                ]
            },
            "requirements": {
                "requirements": [
                    {
                        "requirement_id": "req-scale",
                        "statement": "Design low-latency inference services.",
                        "priority": "critical",
                    }
                ]
            },
            "match_analysis": {
                "matches": [
                    {
                        "requirement_id": "req-scale",
                        "status": "gap",
                        "fact_ids": [],
                        "analysis": "Needs production latency framing.",
                    }
                ],
                "swot": {
                    "strengths": [
                        {
                            "text": "Strong Python testing",
                            "fact_ids": ["fact-python-api"],
                            "requirement_ids": [],
                        }
                    ],
                    "weaknesses": [],
                    "opportunities": [],
                    "threats": [],
                },
                "recruiter_concerns": [
                    {
                        "text": "Verify scale beyond internal tooling",
                        "fact_ids": [],
                        "requirement_ids": ["req-scale"],
                    }
                ],
                "preparation_strategy": [],
            },
            "research": {
                "sources": [
                    {
                        "source_id": "research-safety",
                        "source_tier": "official",
                        "claim_type": "direct",
                        "excerpt": "Acme Robotics invests in verifiable safety benchmarks.",
                    }
                ]
            },
        },
    }


def _settings(tmp_path) -> Settings:
    return Settings(tmp_path, tmp_path / "InterviewWiki", tmp_path / ".simulator")


def test_cloud_text_llm_preserves_multiturn_roles_and_enforces_tool_allowlist(tmp_path):
    captured_bodies: list[dict] = []

    def handler(request):
        captured_bodies.append(json.loads(request.content.decode()))
        return httpx.Response(
            200,
            json={
                "model": "gpt-6.1-sol",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": "Grounded coaching reply."}],
                    }
                ],
                "usage": {"input_tokens": 42, "output_tokens": 12},
            },
        )

    async def exercise():
        service = ProviderService(_settings(tmp_path), httpx.MockTransport(handler))
        service.credentials.set("openai", "sk-test-1234567890")
        binding = Binding(provider="openai", model="gpt-6.1-sol")
        llm = CloudTextLlm(
            service,
            binding,
            "Fallback instruction",
            schema=None,
            allow_tools=True,
            allowed_tool_names=set(COACH_TOOL_NAMES),
        )
        req = LlmRequest(
            model="gpt-6.1-sol",
            config=genai.types.GenerateContentConfig(system_instruction="Dynamic coach instruction"),
            contents=[
                genai.types.Content(role="user", parts=[genai.types.Part(text="Turn 1 user question")]),
                genai.types.Content(role="model", parts=[genai.types.Part(text="Turn 1 coach advice")]),
                genai.types.Content(role="user", parts=[genai.types.Part(text="Turn 2 follow-up")]),
            ],
        )
        req.tools_dict = {"get_candidate_facts": object()}
        responses = [resp async for resp in llm.generate_content_async(req)]
        assert responses and responses[0].content.parts[0].text == "Grounded coaching reply."
        assert llm.metadata["usage"] == {"input_tokens": 42, "output_tokens": 12}

        # Unapproved tool is rejected
        bad_req = LlmRequest(model="gpt-6.1-sol", contents=req.contents)
        bad_req.tools_dict = {"shell_exec": object()}
        with pytest.raises(ValueError, match="unapproved tool"):
            async for _ in llm.generate_content_async(bad_req):
                pass

    asyncio.run(exercise())
    assert len(captured_bodies) == 1
    body = captured_bodies[0]
    assert body["instructions"] == "Dynamic coach instruction"
    assert isinstance(body["input"], list) and len(body["input"]) == 3
    assert [m["role"] for m in body["input"]] == ["user", "assistant", "user"]
    assert "text" not in body  # free-form chat mode when schema=None


def test_synthetic_hallucination_rejection_suite():
    snapshot = _sample_snapshot()

    # 1. Fabricated metric ("reduced latency by 95%") is caught and tagged unverified-in-personalwiki
    hallucinated_metric = {
        "reply": "Highlight how you built a Python test service and reduced latency by 95%.",
        "confirmed_facts": [{"fact_id": "fact-python-api", "statement": "Built a Python test service."}],
        "company_sources": [],
        "suggested_framing": ["Emphasize reliability."],
        "unverified_gaps": [],
        "action_items": ["Practice STAR opening."],
    }
    checked = verify_coach_response(hallucinated_metric, snapshot)
    assert checked["grounding_status"] == "flagged_unverified"
    assert any("95%" in gap and UNVERIFIED_TAG in gap for gap in checked["unverified_gaps"])

    # 2. Fabricated / sensitive / unconfirmed fact_ids are stripped and flagged
    fabricated_facts = {
        "reply": "Based on fact-invented-99 and fact-secret-health, you are ready.",
        "confirmed_facts": [
            {"fact_id": "fact-invented-99", "statement": "Led 500 engineers."},
            {"fact_id": "fact-secret-health", "statement": "Sensitive medical record."},
            {"fact_id": "fact-unconfirmed", "statement": "Unconfirmed draft project."},
        ],
        "company_sources": [{"source_id": "research-fake", "excerpt": "Invented company goal."}],
    }
    checked2 = verify_coach_response(fabricated_facts, snapshot)
    assert checked2["grounding_status"] == "flagged_unverified"
    assert checked2["confirmed_facts"] == []
    assert checked2["company_sources"] == []
    assert any("fact-invented-99" in g and UNVERIFIED_TAG in g for g in checked2["unverified_gaps"])
    assert any("fact-secret-health" in g and UNVERIFIED_TAG in g for g in checked2["unverified_gaps"])
    assert any("research-fake" in g and UNVERIFIED_TAG in g for g in checked2["unverified_gaps"])

    # 3. Grounded response passes cleanly
    grounded = {
        "reply": "You can cite fact-python-api (serving 20 internal engineers) alongside research-safety.",
        "confirmed_facts": [
            {
                "fact_id": "fact-python-api",
                "statement": "Built a Python test service serving 20 internal engineers.",
            }
        ],
        "company_sources": [
            {
                "source_id": "research-safety",
                "excerpt": "Acme Robotics invests in verifiable safety benchmarks.",
            }
        ],
        "suggested_framing": ["Frame how you would design low-latency tests."],
        "unverified_gaps": [],
        "action_items": [{"title": "Prepare gap story", "action_text": "Outline latency testing approach."}],
    }
    checked3 = verify_coach_response(grounded, snapshot)
    assert checked3["grounding_status"] == "verified"
    assert [f["fact_id"] for f in checked3["confirmed_facts"]] == ["fact-python-api"]
    assert [s["source_id"] for s in checked3["company_sources"]] == ["research-safety"]
    assert checked3["unverified_gaps"] == []


def test_full_history_local_tokenize_compaction_guard():
    tokenize_calls = 0

    def handler(request):
        nonlocal tokenize_calls
        if request.url.path == "/props":
            return httpx.Response(200, json={"default_generation_settings": {"n_ctx": 2048}})
        if request.url.path == "/apply-template":
            body = json.loads(request.content.decode())
            prompt = "\n".join(m["content"] for m in body["messages"])
            return httpx.Response(200, json={"prompt": prompt})
        if request.url.path == "/tokenize":
            tokenize_calls += 1
            body = json.loads(request.content.decode())
            # 1 token per char for deterministic testing
            return httpx.Response(200, json={"tokens": list(range(len(body["content"])))})
        return httpx.Response(404)

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            long_history = [
                {"role": "user", "content": "x" * 600},
                {"role": "assistant", "content": "y" * 600},
                {"role": "user", "content": "z" * 300},
            ]
            compacted_msgs, budget, compacted = await compact_local_history(
                client,
                "http://127.0.0.1:8081/v1",
                "local-only",
                "System",
                long_history,
                max_output_tokens=768,
            )
            assert compacted is True
            assert budget >= 512
            assert compacted_msgs[0]["content"].startswith("[Earlier coaching turns compacted")
            assert len(compacted_msgs) < len(long_history) + 1

            # Single oversized turn raises InputBudgetError
            with pytest.raises(InputBudgetError, match="local context budget"):
                await compact_local_history(
                    client,
                    "http://127.0.0.1:8081/v1",
                    "local-only",
                    "System",
                    [{"role": "user", "content": "q" * 2000}],
                    max_output_tokens=768,
                )

    asyncio.run(exercise())
    assert tokenize_calls >= 3


def test_coach_runtime_multiturn_session_and_separate_budget(tmp_path):
    class StubCoachLlm(BaseLlm):
        async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False):
            assert set(llm_request.tools_dict) == set(COACH_TOOL_NAMES)
            # Invoke tool on first turn if not yet called, else return grounded JSON
            has_tool_response = any(
                getattr(p, "function_response", None) for c in llm_request.contents for p in (c.parts or [])
            )
            if not has_tool_response and len(llm_request.contents) == 1:
                yield LlmResponse(
                    content=genai.types.Content(
                        role="model",
                        parts=[
                            genai.types.Part(
                                function_call=genai.types.FunctionCall(
                                    name="get_candidate_facts", args={"query": "Python"}
                                )
                            )
                        ],
                    )
                )
                return
            payload = {
                "reply": "Based on fact-python-api, highlight your Python test service for 20 internal engineers.",
                "confirmed_facts": [
                    {
                        "fact_id": "fact-python-api",
                        "statement": "Built a Python test service serving 20 internal engineers.",
                    }
                ],
                "company_sources": [],
                "suggested_framing": ["Connect testing discipline to Acme Robotics safety benchmarks."],
                "unverified_gaps": [],
                "action_items": [{"title": "Drill Q1", "action_text": "Practice 90-second summary."}],
            }
            yield LlmResponse(
                content=genai.types.Content(role="model", parts=[genai.types.Part(text=json.dumps(payload))])
            )

    async def exercise():
        runtime = CoachRuntime(_settings(tmp_path), max_coach_calls=2)
        try:
            stub = StubCoachLlm(model="stub-coach")
            snap = _sample_snapshot()
            r1 = await runtime.turn(
                "sess-1",
                "How should I frame my Python experience?",
                snapshot=snap,
                phase="pre_interview",
                custom_model=stub,
            )
            assert r1["grounding_status"] == "verified"
            assert r1["confirmed_facts"][0]["fact_id"] == "fact-python-api"
            assert r1["provenance"]["adk_session_id"] == "coach-sess-1"

            r2 = await runtime.turn(
                "sess-1",
                "What follow-up question should I ask?",
                snapshot=snap,
                phase="pre_interview",
                custom_model=stub,
            )
            assert r2["grounding_status"] == "verified"

            with pytest.raises(ProviderError) as budget_err:
                await runtime.turn(
                    "sess-1",
                    "Third turn exceeds budget",
                    snapshot=snap,
                    phase="pre_interview",
                    custom_model=stub,
                )
            assert budget_err.value.code == "CALL_BUDGET"
        finally:
            await runtime.close()

    asyncio.run(exercise())

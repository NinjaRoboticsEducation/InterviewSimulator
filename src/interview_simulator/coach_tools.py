"""Bounded, read-only in-process snapshot and history tools for the ADK Career Coach."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .selection import tokens as lexical_tokens

COACH_TOOL_NAMES: tuple[str, ...] = (
    "get_candidate_facts",
    "get_role_gaps_and_swot",
    "get_company_research",
    "get_run_performance",
    "get_longitudinal_history",
)

_TIER_PRIORITY = {
    "official": 0,
    "primary": 1,
    "reputable-secondary": 2,
    "anecdotal": 3,
}


def _confirmed_non_sensitive_facts(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    raw_facts = snapshot.get("inputs", {}).get("candidate", {}).get("facts", [])
    if not isinstance(raw_facts, list):
        return []
    return [
        fact
        for fact in raw_facts
        if isinstance(fact, dict)
        and fact.get("confidence") == "confirmed"
        and fact.get("sensitive") is False
    ]


def _collect_resume_block_ids(value: Any, found: list[str], seen: set[str]) -> None:
    if isinstance(value, dict):
        block_id = value.get("block_id")
        if isinstance(block_id, str) and block_id and block_id not in seen:
            seen.add(block_id)
            found.append(block_id)
        for item in value.values():
            _collect_resume_block_ids(item, found, seen)
    elif isinstance(value, list):
        for item in value:
            _collect_resume_block_ids(item, found, seen)


@dataclass(frozen=True)
class CoachToolset:
    """Container exposing bounded read-only Career Coach tools by list or name."""

    tools: list[Callable[..., dict[str, Any]]]
    by_name: dict[str, Callable[..., dict[str, Any]]]

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        fn = self.by_name.get(name)
        if fn is None:
            raise ValueError(f"Unknown coach tool: {name}")
        return fn(**(arguments or {}))


def build_coach_toolset(
    snapshot: dict[str, Any],
    store: Any | None = None,
    opportunity: str | None = None,
    run_id: str | None = None,
) -> CoachToolset:
    """Build the 5 pure read-only Python tools bound to one frozen Snapshot v2 and optional store."""
    inputs = snapshot.get("inputs", {})
    default_opportunity = opportunity or str(snapshot.get("reference") or "") or None
    default_run_id = run_id

    def get_candidate_facts(
        query: str = "",
        fact_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Return confirmed, non-sensitive candidate facts from the frozen snapshot."""
        eligible = _confirmed_non_sensitive_facts(snapshot)
        if fact_ids is not None:
            requested = {str(fid) for fid in fact_ids}
            selected = [fact for fact in eligible if str(fact.get("fact_id", "")) in requested]
            selected.sort(key=lambda item: str(item.get("fact_id", "")))
        elif query.strip():
            query_terms = lexical_tokens(query)
            scored: list[tuple[int, str, dict[str, Any]]] = []
            norm_query = query.strip().casefold()
            for fact in eligible:
                statement = str(fact.get("statement", ""))
                fact_terms = lexical_tokens(statement)
                overlap = len(query_terms & fact_terms)
                phrase_hit = 1 if norm_query and norm_query in statement.casefold() else 0
                score = overlap * 10 + phrase_hit * 15
                if score > 0:
                    scored.append((score, str(fact.get("fact_id", "")), fact))
            scored.sort(key=lambda item: (-item[0], item[1]))
            selected = [item[2] for item in scored[:12]]
        else:
            selected = sorted(eligible, key=lambda item: str(item.get("fact_id", "")))[:12]

        return {
            "facts": [
                {
                    "fact_id": str(fact.get("fact_id", "")),
                    "kind": str(fact.get("kind", "")),
                    "statement": str(fact.get("statement", "")),
                    "qualifiers": dict(fact.get("qualifiers") or {}),
                }
                for fact in selected
            ],
            "total_confirmed": len(eligible),
        }

    def get_role_gaps_and_swot(requirement_id: str | None = None) -> dict[str, Any]:
        """Return SWOT, recruiter concerns, preparation strategy, gaps, and linked resume block IDs."""
        match_analysis = inputs.get("match_analysis") or {}
        req_list = (inputs.get("requirements") or {}).get("requirements", [])
        req_by_id = {
            str(item.get("requirement_id", "")): item for item in req_list if isinstance(item, dict)
        }
        matches = [item for item in match_analysis.get("matches", []) if isinstance(item, dict)]

        counts = {"match": 0, "partial": 0, "gap": 0, "unknown": 0}
        for item in matches:
            status = str(item.get("status", ""))
            if status in counts:
                counts[status] += 1

        if requirement_id:
            filtered_matches = [
                item for item in matches if str(item.get("requirement_id", "")) == requirement_id
            ]
        else:
            filtered_matches = [
                item for item in matches if str(item.get("status", "")) in {"gap", "unknown", "partial"}
            ]

        gap_details = []
        for item in filtered_matches[:20]:
            rid = str(item.get("requirement_id", ""))
            req = req_by_id.get(rid, {})
            gap_details.append(
                {
                    "requirement_id": rid,
                    "status": str(item.get("status", "")),
                    "priority": str(req.get("priority", "")),
                    "category": str(req.get("category", "")),
                    "statement": str(req.get("statement", "")),
                    "analysis": str(item.get("analysis", "")),
                    "fact_ids": [str(fid) for fid in item.get("fact_ids", [])],
                }
            )

        resume_block_ids: list[str] = []
        resume_content = inputs.get("resume_content")
        if isinstance(resume_content, dict):
            en_locale = (resume_content.get("locales") or {}).get("en")
            if isinstance(en_locale, dict):
                _collect_resume_block_ids(en_locale, resume_block_ids, set())

        claim_ledger = inputs.get("claim_ledger") or {}
        confirmation_claims = [
            {
                "claim_id": str(item.get("claim_id", "")),
                "block_id": str(item.get("block_id", "")),
                "artifact": str(item.get("artifact", "")),
                "text": str(item.get("text", "")),
                "fact_ids": [str(fid) for fid in item.get("fact_ids", [])],
            }
            for item in claim_ledger.get("claims", [])
            if isinstance(item, dict) and item.get("validation") == "candidate-confirmation-required"
        ][:15]

        return {
            "requirements_summary": counts,
            "gaps_and_partials": gap_details,
            "swot": match_analysis.get("swot")
            or {"strengths": [], "weaknesses": [], "opportunities": [], "threats": []},
            "recruiter_concerns": list(match_analysis.get("recruiter_concerns") or [])[:10],
            "preparation_strategy": list(match_analysis.get("preparation_strategy") or [])[:10],
            "resume_block_ids": resume_block_ids[:40],
            "confirmation_required_claims": confirmation_claims,
        }

    def get_company_research(topic: str = "") -> dict[str, Any]:
        """Return grounded company research excerpts with source_id provenance tags."""
        sources = [
            item
            for item in (inputs.get("research") or {}).get("sources", [])
            if isinstance(item, dict)
        ]
        topic_terms = lexical_tokens(topic) if topic.strip() else set()
        norm_topic = topic.strip().casefold()

        scored: list[tuple[int, int, int, str, dict[str, Any]]] = []
        for item in sources:
            tier_rank = _TIER_PRIORITY.get(str(item.get("source_tier", "")), 9)
            claim_rank = 0 if item.get("claim_type") == "direct" else 1
            text = f"{item.get('title', '')} {item.get('publisher', '')} {item.get('excerpt', '')}"
            overlap = len(topic_terms & lexical_tokens(text)) if topic_terms else 0
            phrase_hit = 1 if norm_topic and norm_topic in text.casefold() else 0
            relevance = overlap * 10 + phrase_hit * 15
            if topic_terms and relevance == 0:
                continue
            scored.append((-relevance, tier_rank, claim_rank, str(item.get("source_id", "")), item))

        scored.sort(key=lambda entry: (entry[0], entry[1], entry[2], entry[3]))
        return {
            "sources": [
                {
                    "source_id": str(item.get("source_id", "")),
                    "title": str(item.get("title", "")),
                    "publisher": str(item.get("publisher", "")),
                    "source_tier": str(item.get("source_tier", "")),
                    "claim_type": str(item.get("claim_type", "")),
                    "published_at": str(item.get("published_at", "")),
                    "excerpt": str(item.get("excerpt", "")),
                    "url": str(item.get("url", "")),
                }
                for _, _, _, _, item in scored[:10]
            ]
        }

    def get_run_performance(
        run_id: str | None = None,
        ordinal: int | None = None,
    ) -> dict[str, Any]:
        """Return confirmed answers, immutable scores, gaps, and STAR baselines for one run."""
        target_id = run_id or default_run_id
        if store is None or not target_id:
            return {"available": False, "reason": "No run store or run_id available", "items": []}
        try:
            run = store.get_run(target_id)
        except (KeyError, ValueError):
            return {"available": False, "reason": f"Run not found: {target_id}", "items": []}

        plans_by_qid = {
            str(plan.get("question_id", "")): plan
            for plan in (inputs.get("answer_plans") or {}).get("questions", [])
            if isinstance(plan, dict) and plan.get("question_id")
        }
        answers_by_ord = {
            int(ans["ordinal"]): ans for ans in run.get("answers", []) if isinstance(ans, dict)
        }
        evaluations = run.get("evaluations") or {}

        items: list[dict[str, Any]] = []
        for idx, question in enumerate(run.get("questions", []), 1):
            if ordinal is not None and idx != ordinal:
                continue
            answer = answers_by_ord.get(idx)
            evaluation = evaluations.get(str(idx)) or evaluations.get(idx) or {}
            plan = plans_by_qid.get(str(question.get("question_id", "")), {})
            entry: dict[str, Any] = {
                "ordinal": idx,
                "question_id": str(question.get("question_id", "")),
                "category": str(question.get("category", "")),
                "question": str(question.get("text", "")),
                "answered": answer is not None,
                "skipped": bool(answer.get("skipped")) if answer else False,
                "answer_text": str(answer.get("text", "")) if answer and not answer.get("skipped") else "",
                "score": evaluation.get("score"),
                "dimensions": evaluation.get("dimensions"),
                "strength": evaluation.get("strength", ""),
                "improvement": evaluation.get("improvement", ""),
                "reason": evaluation.get("reason", ""),
                "reference_answer": str(
                    question.get("reference_answer") or plan.get("reference_answer") or ""
                ),
                "star": question.get("star") or plan.get("star"),
            }
            items.append(entry)

        return {
            "available": True,
            "run_id": str(run.get("run_id", target_id)),
            "opportunity": str(run.get("opportunity", "")),
            "locale": str(run.get("locale", "")),
            "status": str(run.get("status", "")),
            "report_state": str(run.get("report_state", "")),
            "items": items,
        }

    def get_longitudinal_history(
        opportunity: str | None = None,
        locale: str | None = None,
    ) -> dict[str, Any]:
        """Return cross-run score trends, recurring weak categories, and open action items."""
        target_opp = opportunity or default_opportunity
        if store is None or not target_opp:
            return {
                "available": False,
                "reason": "No run store or opportunity available",
                "profiles": {},
                "recent_runs": [],
                "action_items": [],
            }

        locales_to_query = [locale] if locale else ["en", "ja", "zh-Hant"]
        profiles: dict[str, Any] = {}
        weak_categories: list[dict[str, Any]] = []
        for loc in locales_to_query:
            profile = store.practice_profile(target_opp, loc)
            if profile.get("runs", 0) > 0 or locale is not None:
                profiles[loc] = profile
                for cat, stats in (profile.get("categories") or {}).items():
                    weak_categories.append(
                        {
                            "locale": loc,
                            "category": cat,
                            "average": stats.get("average", 0.0),
                            "latest": stats.get("latest", 0.0),
                            "assessed": stats.get("assessed", 0),
                            "skipped": stats.get("skipped", 0),
                        }
                    )
        weak_categories.sort(key=lambda item: (float(item["average"]), item["category"]))

        recent_runs = [
            {
                "run_id": str(r.get("run_id", "")),
                "locale": str(r.get("locale", "")),
                "status": str(r.get("status", "")),
                "report_state": str(r.get("report_state", "")),
                "created_at": r.get("created_at"),
            }
            for r in store.list_runs()
            if r.get("opportunity") == target_opp and (locale is None or r.get("locale") == locale)
        ][:10]

        action_items: list[dict[str, Any]] = []
        list_actions = getattr(store, "list_action_items", None)
        if callable(list_actions):
            action_items = list(list_actions(opportunity=target_opp, status="open"))[:20]

        return {
            "available": True,
            "opportunity": target_opp,
            "profiles": profiles,
            "weak_categories": weak_categories[:10],
            "recent_runs": recent_runs,
            "action_items": action_items,
        }

    tools: list[Callable[..., dict[str, Any]]] = [
        get_candidate_facts,
        get_role_gaps_and_swot,
        get_company_research,
        get_run_performance,
        get_longitudinal_history,
    ]
    return CoachToolset(tools=tools, by_name={fn.__name__: fn for fn in tools})


def build_coach_tools(
    snapshot: dict[str, Any],
    store: Any | None = None,
    opportunity: str | None = None,
    run_id: str | None = None,
) -> list[Callable[..., dict[str, Any]]]:
    """Return the 5 bounded read-only Python callables for ADK Career Coach tool calling."""
    return build_coach_toolset(snapshot, store=store, opportunity=opportunity, run_id=run_id).tools

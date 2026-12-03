"""Evidence selection and the mandatory example contract, shared by both interfaces."""

from __future__ import annotations

from typing import Any

from .selection import tokens as lexical_tokens

CONTRACT_VERSION = 4
KINDS = ("fact", "company", "prospective", "motivation", "question", "bridge")


class CoachingValidationError(ValueError):
    def __init__(self, code: str, clause: int | None = None):
        self.code, self.clause = code, clause
        super().__init__(code)


def has_example(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and all(
            isinstance(value.get(k), str) and bool(value[k].strip())
            for k in ("example", "why_it_works", "outline", "next_action")
        )
        and isinstance(value.get("fact_ids"), list)
    )


def example_count(run: dict) -> int:
    return sum(has_example(e.get("coaching")) for e in run["evaluations"].values())


def evidence_packet(snapshot: dict, question: dict, facts: dict[str, str]) -> tuple[dict, dict]:
    """Bound context using question links, compatibility matches, then lexical relevance."""
    requirements = snapshot["inputs"]["requirements"].get("requirements", [])
    selected_requirements = [r for r in requirements if r["requirement_id"] in question["requirement_ids"]]
    tokens = lexical_tokens(question["text"])
    linked = list(question["fact_ids"])
    for match in snapshot["inputs"].get("match_analysis", {}).get("matches", []):
        if match.get("requirement_id") in question["requirement_ids"] and match.get("status") in {
            "match",
            "partial",
        }:
            linked.extend(match.get("fact_ids", []))
    ranked = sorted(facts, key=lambda fid: (-len(tokens & lexical_tokens(facts[fid])), fid))
    ids = list(dict.fromkeys([*linked, *ranked]))[:4]
    candidate = {fid: facts[fid] for fid in ids if fid in facts}
    company = {"requirement:" + r["requirement_id"]: r["statement"] for r in selected_requirements[:3]}
    sources = snapshot["inputs"].get("research", {}).get("sources", [])
    sources = sorted(sources, key=lambda s: s.get("source_id") not in question.get("source_ids", []))
    for source in sources:
        if len(company) >= 6:
            break
        if (
            source.get("source_tier") in {"official", "primary"}
            and source.get("claim_type") == "direct"
            and source.get("source_id")
            and source.get("excerpt")
        ):
            company["company:" + source["source_id"]] = source["excerpt"]
    return candidate, {**question, "company_evidence": company, "coaching_contract": CONTRACT_VERSION}


def _extract_analysis_items(
    items: Any, confirmed_fact_ids: set[str], limit: int = 4
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    if not isinstance(items, list):
        return result
    for item in items:
        if len(result) >= limit:
            break
        if isinstance(item, str) and item.strip():
            result.append({"text": item.strip()[:300], "fact_ids": [], "requirement_ids": []})
        elif isinstance(item, dict) and isinstance(item.get("text"), str) and item["text"].strip():
            fids = [
                str(fid)
                for fid in item.get("fact_ids", [])
                if isinstance(fid, str) and fid in confirmed_fact_ids
            ]
            rids = [str(rid) for rid in item.get("requirement_ids", []) if isinstance(rid, str)]
            result.append({"text": item["text"].strip()[:300], "fact_ids": fids, "requirement_ids": rids})
    return result


def role_strategy_brief(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Assemble a compact, PII-free role readiness brief from Snapshot v1 or v2."""
    inputs = snapshot.get("inputs") or {}
    confirmed_facts = [
        f
        for f in (inputs.get("candidate") or {}).get("facts", [])
        if isinstance(f, dict) and f.get("confidence") == "confirmed" and f.get("sensitive") is False
    ]
    confirmed_fact_ids = {str(f["fact_id"]) for f in confirmed_facts if f.get("fact_id")}

    requirements_list = [
        r for r in (inputs.get("requirements") or {}).get("requirements", []) if isinstance(r, dict)
    ]
    req_by_id = {str(r["requirement_id"]): r for r in requirements_list if r.get("requirement_id")}

    match_analysis = inputs.get("match_analysis") or {}
    matches = [m for m in match_analysis.get("matches", []) if isinstance(m, dict)]
    counts = {"match": 0, "partial": 0, "gap": 0, "unknown": 0}
    priority_ranks = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    gap_ranks = {"gap": 0, "unknown": 1, "partial": 2}
    raw_gaps: list[tuple[tuple[int, int, str], dict[str, Any]]] = []
    for match in matches:
        status = str(match.get("status", ""))
        if status in counts:
            counts[status] += 1
        rid = str(match.get("requirement_id", ""))
        if status in gap_ranks:
            req = req_by_id.get(rid, {})
            priority = str(req.get("priority", "medium"))
            raw_gaps.append(
                (
                    (priority_ranks.get(priority, 4), gap_ranks[status], rid),
                    {
                        "requirement_id": rid,
                        "priority": priority,
                        "status": status,
                        "statement": str(req.get("statement", ""))[:240],
                        "analysis": str(match.get("analysis", ""))[:280],
                    },
                )
            )
    raw_gaps.sort(key=lambda pair: pair[0])
    priority_gaps = [item for _, item in raw_gaps[:6]]

    raw_swot = match_analysis.get("swot")
    swot_raw: dict[str, Any] = raw_swot if isinstance(raw_swot, dict) else {}
    swot: dict[str, list[str]] = {}
    for quadrant in ("strengths", "weaknesses", "opportunities", "threats"):
        parsed = _extract_analysis_items(swot_raw.get(quadrant), confirmed_fact_ids, limit=3)
        swot[quadrant] = [entry["text"] for entry in parsed]

    recruiter_concerns = _extract_analysis_items(
        match_analysis.get("recruiter_concerns"), confirmed_fact_ids, limit=4
    )
    preparation_strategy = _extract_analysis_items(
        match_analysis.get("preparation_strategy"), confirmed_fact_ids, limit=4
    )

    # Snapshot v2 optional resume_content (strictly PII-free: never read candidate contact fields).
    resume_positioning: list[dict[str, str]] = []
    resume_block_ids: list[str] = []
    resume_content = inputs.get("resume_content")
    if isinstance(resume_content, dict):
        locales = resume_content.get("locales")
        if isinstance(locales, dict):
            primary_locale = locales.get("en") or locales.get("ja")
            if isinstance(primary_locale, dict):
                for signal in primary_locale.get("signals", [])[:4]:
                    if isinstance(signal, dict) and signal.get("block_id") and signal.get("text"):
                        resume_positioning.append(
                            {
                                "block_id": str(signal["block_id"]),
                                "label": str(signal.get("label", ""))[:80],
                                "text": str(signal["text"])[:240],
                            }
                        )
            seen_blocks: set[str] = set()
            for loc_data in locales.values():
                if not isinstance(loc_data, dict):
                    continue
                for section in (
                    "signals",
                    "professional_experience",
                    "expertise",
                    "self_pr",
                    "self_introduction",
                ):
                    entries = loc_data.get(section)
                    if not isinstance(entries, list):
                        continue
                    for entry in entries:
                        if isinstance(entry, dict) and isinstance(entry.get("block_id"), str):
                            seen_blocks.add(entry["block_id"])
            resume_block_ids = sorted(seen_blocks)[:24]

    # Snapshot v2 optional claim_ledger confirmation items.
    confirmation_required_claims: list[dict[str, Any]] = []
    claim_ledger = inputs.get("claim_ledger")
    if isinstance(claim_ledger, dict):
        for claim in claim_ledger.get("claims", []):
            if len(confirmation_required_claims) >= 6:
                break
            if isinstance(claim, dict) and claim.get("validation") == "candidate-confirmation-required":
                confirmation_required_claims.append(
                    {
                        "claim_id": str(claim.get("claim_id", "")),
                        "block_id": str(claim.get("block_id", "")),
                        "artifact": str(claim.get("artifact", "")),
                        "locale": str(claim.get("locale", "")),
                        "text": str(claim.get("text", ""))[:240],
                        "fact_ids": [
                            str(fid)
                            for fid in claim.get("fact_ids", [])
                            if isinstance(fid, str) and fid in confirmed_fact_ids
                        ],
                    }
                )

    return {
        "snapshot_version": int(snapshot.get("snapshot_version", 1)),
        "opportunity": str(snapshot.get("reference", "")),
        "company": str(snapshot.get("company", "")),
        "role": str(snapshot.get("role", "")),
        "requirements_summary": {**counts, "total": len(requirements_list)},
        "priority_gaps": priority_gaps,
        "swot": swot,
        "recruiter_concerns": recruiter_concerns,
        "preparation_strategy": preparation_strategy,
        "resume_positioning": resume_positioning,
        "confirmation_required_claims": confirmation_required_claims,
        "confirmed_fact_count": len(confirmed_fact_ids),
        "resume_block_ids": resume_block_ids,
    }

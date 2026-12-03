# PersonalInterviewSimulator — Agent Instructions

Inherit [../AGENTS.md](../AGENTS.md). Open `ADKApplications/` as workspace root for shared skills and MCP discovery; this adapter preserves core guardrails when `PersonalInterviewSimulator/` is opened standalone.

## Developer-Docs Wiki vs. Runtime Domain Wiki

- **Developer-docs `wiki_id`:** `personal_interview_simulator_adk` (`../ADKWiki_Librarian/wikis/PersonalInterviewSimulator_wiki/`).
- **Query CLI fallback:** `python3 -B ../ADKWiki_Librarian/manager.py {list,status,query,read} personal_interview_simulator_adk ...` (prefer `wiki_*` MCP tools when connected).
- **Strict isolation:** Nested `InterviewWiki/` and `InterviewWiki/PersonalWiki/` are **runtime domain wikis** governed by `InterviewWiki/AGENTS.md` — never mix them with developer docs or run `ADKWiki_Librarian` commands against `InterviewWiki/`.
- **Code navigation:** `.serena/` index is present; prefer Serena symbol tools over whole-file reads.

## Verified Stack & ADK Profile

- **ADK & Runtime:** `google-adk[db]==2.10.0` pinned in `pyproject.toml` + `uv.lock` (`Workflow`, `@node`, `Context`, `RequestInput`, `DatabaseSessionService`, plus `BaseAgent` in `agents/interview_practice/agent.py` for ADK Web).
- **Frontend & `modern-web-guidance` Boundary:** `modern-web-guidance` (or offline `../.agents/skills/modern-web-guidance/guides/`) applies **ONLY** to `src/interview_simulator/static/`. It is **EXPLICITLY EXEMPT** for `InterviewWiki`'s fixed `method-v1` resume template (immutable per `InterviewWiki/AGENTS.md`).

## Offline Verification Commands

Run from `PersonalInterviewSimulator/` (no installs or live servers required):
- **Offline tests:** `.venv/bin/pytest -m "not model and not hardware"`
- **Lint & typecheck:** `.venv/bin/ruff check` and `.venv/bin/mypy src`
- **Browser logic & read-only doctor:** `node tests/browser_state.cjs`, `node tests/browser_voice.cjs`, and `.venv/bin/interview-simulator doctor`

## Loopback Ports & Safety Boundaries

- **Ports:** Built-in/ADK UI (`8765`), local `llama.cpp` (`8081` — collides with `EchoLearning` whisper and `RumianpanV2` static preview), optional Ollama (`11434`).
- **Private data & Git preservation:** Strictly protect `.simulator/`, `InterviewWiki/PersonalWiki/`, `InterviewWiki/Output/`, `.env`, and `models/`. Independent Git repo (`main`) has an existing mixed index — **never** run `git add`, `git rm`, `git reset`, or `git commit` unless explicitly authorized.

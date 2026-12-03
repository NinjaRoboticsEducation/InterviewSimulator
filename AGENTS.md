# PersonalInterviewSimulator — Agent Instructions

Inherit [../AGENTS.md](../AGENTS.md). Open `ADKApplications/` as workspace root for shared skills and MCP discovery; this adapter preserves core guardrails when `PersonalInterviewSimulator/` is opened standalone.

## Developer-Docs Wiki vs. Runtime Domain Wiki

- **Developer-docs `wiki_id`:** `personal_interview_simulator_adk` (`../ADKWiki_Librarian/wikis/PersonalInterviewSimulator_wiki/`).
- **Query CLI fallback:** `python3 -B ../ADKWiki_Librarian/manager.py {list,status,query,read} personal_interview_simulator_adk ...` (prefer `wiki_*` MCP tools when connected).
- **Strict isolation:** Nested `InterviewWiki/` and `InterviewWiki/PersonalWiki/` are **runtime domain wikis** governed by `InterviewWiki/AGENTS.md` — never mix them with developer docs or run `ADKWiki_Librarian` commands against `InterviewWiki/`.
- **Code navigation:** `.serena/` index is present; prefer Serena symbol tools over whole-file reads.

## Verified Stack & ADK Profile

- **ADK & Runtime:** `google-adk[db]==2.10.0` pinned in `pyproject.toml` + `uv.lock` (`Workflow`, `@node`, `Context`, `RequestInput`, `DatabaseSessionService`, `EventsCompactionConfig`, plus `InterviewChatAgent` ADK 2.x `Workflow` in `agents/interview_practice/agent.py` for ADK Web).
- **Dual-Mode Architecture:** `LocalAdk` (`adk_runtime.py`) keeps `mode="single_turn"` immutable exam evaluation/scoring, while `CoachRuntime` (`coach_runtime.py`) powers persistent multi-turn Career-Coach sessions (`pre_interview`, `mid_interview`, `post_interview`, `longitudinal`) with 5 read-only in-process snapshot tools (`coach_tools.py`), full-history `/apply-template` + `/tokenize` local context guards, and a two-stage zero-fabrication grounding verifier.
- **State, Snapshots & Web Surface:** SQLite Schema v4 (`storage.py`, `17` tables in `.simulator/question-bank.sqlite`, adding `coaching_sessions`, `coaching_turns`, `career_action_items` with `.pre-v4.sqlite` integrity-checked pre-migration backup), Portability v2 (`"format": 2` retaining `"format": 1` restore compatibility), Snapshot v2 (`wiki.py`, PII-stripped `resume-content.json` + `claim-ledger.json` alongside the 6 core files), non-mutating `Simulations/<run-id>/evidence-followups.md`, and `54` FastAPI routes (`webapp.py`) under strict CSP (`style-src 'self'`, zero `'unsafe-inline'`).
- **Frontend & `modern-web-guidance` Boundary:** `modern-web-guidance` (or offline `../.agents/skills/modern-web-guidance/guides/`) applies **ONLY** to `src/interview_simulator/static/`. It is **EXPLICITLY EXEMPT** for `InterviewWiki`'s fixed `method-v1` resume template (immutable per `InterviewWiki/AGENTS.md`).

## Offline Verification Commands

Run from `PersonalInterviewSimulator/` (no installs or live servers required):
- **Offline simulator tests:** `.venv/bin/pytest -m "not model and not hardware"`
- **Offline `InterviewWiki` standalone tests:** `InterviewWiki/.venv/bin/pytest InterviewWiki/tests`
- **Lint (simulator + `InterviewWiki`):** `.venv/bin/ruff check src agents scripts tests InterviewWiki/src InterviewWiki/tests` and `.venv/bin/ruff format --check src agents scripts tests`
- **Typecheck (simulator + `InterviewWiki`):** `.venv/bin/mypy src agents` and `.venv/bin/mypy --config-file InterviewWiki/pyproject.toml InterviewWiki/src`
- **Browser logic & read-only doctor:** `node tests/browser_state.cjs`, `node tests/browser_voice.cjs`, and `.venv/bin/interview-simulator doctor`

## Loopback Ports & Safety Boundaries

- **Ports:** Built-in/ADK UI (`8765`), local `llama.cpp` (`8081` default `local-server`, or **Option A shared `:8080`** via `INTERVIEW_SIMULATOR_MODEL_URL=http://127.0.0.1:8080/v1` + `Qwen3.5-9B-Q6_K.gguf` — Step 2 auto-probes configured URL, `:8080`, and `:8081`; note `:8081` collides with `EchoLearning` whisper and `RumianpanV2` static preview), optional Ollama (`11434`). Use `INTERVIEW_SIMULATOR_STATE_DIR` to isolate test/audit state directories.
- **Single-Monorepo Git & Private Data Preservation:** `PersonalInterviewSimulator/` is a single privacy-hardened Git monorepo (`main`) tracking both simulator and `InterviewWiki/` source code while `.gitignore` excludes `InterviewWiki/PersonalWiki/raw/`, `InterviewWiki/PersonalWiki/wiki/`, `InterviewWiki/PersonalWiki/.llmwiki/`, `InterviewWiki/.interviewwiki/`, `InterviewWiki/JobDescriptions/`, `InterviewWiki/Output/`, `.simulator/`, `.env`, `models/`, `*.gguf`, and `*.sqlite*`. **Never** commit private data or run `git add`, `git rm`, `git reset`, or `git commit` unless explicitly authorized.

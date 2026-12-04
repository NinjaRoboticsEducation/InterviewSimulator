# InterviewSimulator

**Private, evidence-grounded interview practice and interactive Career Coach powered by Google ADK 2.10.0, PersonalWiki, and InterviewWiki.**

## 1. What this project does

InterviewSimulator helps you practise for a real job using your confirmed career history instead of AI guesswork. You prepare your career records in **PersonalWiki**, build a role package in **InterviewWiki**, and practise ten structured interview questions by voice or keyboard. English (`en`), Japanese (`ja`), and Traditional Chinese (`zh-Hant`, with Mandarin speech) are supported across the interface, speech pipeline, scoring, and coaching.

Three principles guide every session:

1. **Audio stays on your device:** Microphone recording, `whisper.cpp` transcription, and spoken question playback always run locally on your computer—even when you select a cloud text model.
2. **Confirmed facts only:** Only candidate facts marked `confidence == "confirmed"` and non-sensitive (`sensitive: false`) enter simulation snapshots and Career-Coach tools. Contact details (`email`, `phone`, `website`, `linkedin`, `youtube`, `photo`) are stripped from `resume-content.json` before Snapshot v2 storage or LLM dispatch.
3. **Immutable scores alongside interactive coaching:** Your 5-dimension rubric score reflects only the evidence inside your confirmed practice answers and never predicts a hiring decision. Alongside scoring, the **Career Coach** helps you plan before the interview, review drafts before submission, debrief weak areas after your report, and track action items across runs—flagging any unverified claim as `unverified-in-personalwiki` instead of inventing experience.

```mermaid
flowchart LR
    P["1. Review PersonalWiki (Confirmed Facts)"] --> W["2. Prepare InterviewWiki Job Package"]
    J["Job Description and Public Research"] --> W
    W -->|"Read-Only Snapshot v2 (PII Stripped)"| B["3. Role Strategy Brief and Model Setup"]
    B --> C["4. Pre-Interview Coach (Optional)"]
    B --> I["5. Practise 10 Answers (Voice or Text)"]
    I --> R["6. Review Drafts and Optional Draft Coach"]
    R --> E["7. Lock Answers, Score, and Debrief"]
    E --> F["Career Action Plan and evidence-followups.md"]
```

---

## 2. Architecture & 6-Step Career-Coach Workflow

```mermaid
flowchart TD
    S1["Step 1: Get started (UI Language EN / JA / ZH-Hant)"]
    S2["Step 2: Select Model (Auto-Detect Local :8080 / :8081 or Cloud / Ollama)"]
    S3["Step 3: Select Job (Role Strategy Brief + Longitudinal Progress + Pre-Interview Coach)"]
    S4["Step 4: Start Interview (10 Questions + Local Voice / Text Composer)"]
    S5["Step 5: Review Answers (Edit Drafts + Ask Coach to Review Draft)"]
    S6["Step 6: Interview Report (Immutable Scores + Coach Debrief + Action Plan + Saved Runs)"]

    S1 --> S2 --> S3 --> S4 --> S5 --> S6
```

| Step / Mode | What happens | Where data lives |
|---|---|---|
| **Step 1 — Get started** | Choose the interface language (`en`, `ja`, `zh-Hant`) and review local-audio privacy rules. | Browser state only |
| **Step 2 — Select Model** | Auto-probes local `llama-server` (`:8080`, `:8081`, or `INTERVIEW_SIMULATOR_MODEL_URL`) or scans offline `.gguf` files; connects Google, OpenAI, Anthropic, or Ollama (`Own computer` or `Official cloud`). | `.simulator/model-settings.json` (keys stay in memory or native OS vault) |
| **Step 3 — Select Job** | Inspects the **Role Strategy & Readiness Brief** (match/partial/gap/unknown requirement pills, recruiter concerns, SWOT highlights, longitudinal score trends, confirmation-needed claims), chooses **Exam** or **Coached rehearsal**, and optionally chats with the **Pre-Interview Coach**. | Read-only Snapshot v2 (`InterviewWiki/Output/...`) + SQLite v4 |
| **Step 4 — Start Interview** | Answers 10 questions (plus greeting and closing) via local `whisper.cpp` voice recording or keyboard. **Extend recording** appends segments; **Record answer** replaces after transcription. | `.simulator/question-bank.sqlite` + ADK `Workflow` sessions |
| **Step 5 — Review answers** | Revisits confirmed answers before scoring locks them. Optional **Ask Coach to Review Draft** gives pre-scoring coaching feedback against your confirmed `fact_ids` and STAR plans. | `.simulator/question-bank.sqlite` (`answer_versions`) |
| **Step 6 — Interview report** | Generates immutable 5-dimension rubric scores, 10 grounded examples, Markdown / standalone HTML / Print exports, **Interactive Career-Coach Debrief** (Confirmed Facts vs. Suggested Framing / Unverified Gaps), **Career Action Plan** checklist, **Grant +12 calls & resume** recovery, and **Saved interviews**. | `InterviewWiki/Output/<company>/<opp>/Simulations/<run-id>/` + SQLite v4 |

---

## 3. Quick start: from installation to your first report

### Choose hardware and an installation profile

| Profile / Device | Practical starting point |
|---|---|
| Reference hardware | **2018 Mac mini**, 3 GHz six-core Intel Core i5, **32 GB RAM**, macOS Sequoia 15.7.9. Local model and synthetic speech checks were performed on this machine. |
| Newer Mac | Apple Silicon with 16 GB or more is a reasonable starting point; use 32 GB when running several applications. Configure and test its own voices. |
| Windows / Linux PC | A conservative local 9B setup uses 32 GB RAM. Text adapters and installation logic have automated tests; physical voice/device qualification remains open. |
| Cloud text | No local Qwen download or `llama-server` is needed when **every enabled text task** uses a cloud model. Local voice still needs `whisper.cpp`, `ffmpeg`, and OS/Piper voices. |
| Storage | Allow at least 10 GB for 9B, whisper small, environments, and download headroom; leave extra space for private source files and practice history. |

| Installation Profile | Python apps | Qwen / `llama-server` | Local recording & transcription | Local question playback |
|---|---|---|---|---|
| `cloud-text` | Required | Not needed | Optional | Optional |
| `cloud-local-voice` | Required | Not needed | `whisper.cpp`, multilingual `ggml-small.bin`, `ffmpeg` | Installed OS voice, or Piper / Open JTalk |
| `local-text` | Required | Required | Optional | Optional |
| `local-voice` | Required | Required | `whisper.cpp`, multilingual `ggml-small.bin`, `ffmpeg` | Installed OS voice, or Piper / Open JTalk |

### Step 1 — Install the monorepo project

Install [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/). On macOS, install [Homebrew](https://brew.sh/) if you want the setup script to install native tools.

```sh
git clone <your-repository-url>
cd PersonalInterviewSimulator
```

A clone includes both `PersonalInterviewSimulator` and `InterviewWiki` source code in one privacy-hardened monorepo, while `.gitignore` excludes your private resumes, job packages, API keys, `.simulator/` databases, reports, and downloaded model files.

**Intel Mac prerequisite:** the locked `cryptography` package compiles from source on Intel Mac. Install Apple's command-line tools, Rust, and OpenSSL first—even for `cloud-text`:

```sh
xcode-select --install
brew install openssl@3 rust pkgconf
```

See the [official cryptography build guide](https://cryptography.io/en/latest/installation/#building-cryptography-on-macos) if needed; do not downgrade the locked dependency.

**macOS / Linux:** preview the installation, then run your chosen profile:

```sh
sh scripts/setup.sh --profile local-voice --model 9b --dry-run
sh scripts/setup.sh --profile local-voice --model 9b --install-native
```

For cloud text only:

```sh
sh scripts/setup.sh --profile cloud-text
```

**Windows PowerShell:**

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -Profile local-voice -Model 9b -DryRun
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -Profile local-voice -Model 9b -InstallNative
```

Windows requires Git, CMake, a C++ build environment, and FFmpeg on `PATH` when building native tools. See the [platform installation and voice guide](doc/installation/LOCAL_VOICE_SETUP.md).

The installer installs Python 3.13 and the three locked Python environments (`PersonalInterviewSimulator`, `InterviewWiki`, `InterviewWiki/PersonalWiki`), verifies SHA-256 model checksums from [the download manifest](config/download-manifest.json), and creates `.env` only when absent. Copied `.venv` folders are backed up under `.simulator/environment-backups/` and recreated cleanly.

For manual Python-only setup:

```sh
uv python install 3.13
uv sync --locked
(cd InterviewWiki && uv sync --locked)
(cd InterviewWiki/PersonalWiki && uv sync --locked)
```

### Step 2 — Build and review `PersonalWiki`

From `InterviewWiki/PersonalWiki`:

```sh
uv run llmwiki init
uv run llmwiki doctor
```

Place your original files under `raw/`: resumes in `raw/articles/`, career notes in `raw/notes/`, certificates in `raw/papers/`, and portfolio images (plus optional `Profile.png`/`Profile.jpg`) in `raw/media/`. Register each file:

```sh
uv run llmwiki source add raw/articles/MyResume.pdf
uv run llmwiki source list
```

Follow the ingestion and review workflow in [PersonalWiki/AGENTS.md](InterviewWiki/PersonalWiki/AGENTS.md). With an AI coding assistant, you can ask:

> Read InterviewWiki/PersonalWiki/AGENTS.md and its ingestion and review skills. Build source-linked wiki pages from my files, preserve the originals, check every career claim against its source, and show uncertainties for my review.

Review the generated pages, resolve unsupported claims, and verify strict lint passes:

```sh
uv run llmwiki lint --strict
```

Only confirmed, non-sensitive facts are eligible for simulation and coaching. Machine-generated reviews never count as human verification.

### Step 3 — Register and prepare a job in `InterviewWiki`

Return to `InterviewWiki/`. Create a company/opportunity folder and place the job description here:

```text
JobDescriptions/example-company/python-engineer/sources/JobDescription.md
```

Then run:

```sh
uv run interviewwiki init
uv run interviewwiki candidate migrate
uv run interviewwiki opportunity register example-company/python-engineer
uv run interviewwiki task prepare example-company/python-engineer --kind full-package
```

Complete the company-research and full-package workflows described in [InterviewWiki/AGENTS.md](InterviewWiki/AGENTS.md) and [its guide](InterviewWiki/README.md) so the package includes sourced company research, compatibility analysis (`match-analysis.json`), interview question/STAR plans (`answer-plans.json`), claim ledger (`claim-ledger.json`), and tailored resume (`resume-content.json` + HTML/PDF). Validate strictly and finalize:

```sh
uv run interviewwiki task validate example-company/python-engineer --kind full-package --strict
uv run interviewwiki task finalize example-company/python-engineer --kind full-package
```

Back at `PersonalInterviewSimulator/`, `uv run interview-simulator jobs` lists ready opportunities and explains any missing preparation.

### Step 4 — Configure local models, Option A shared server, and voices

Skip Qwen setup if **all** enabled text tasks will use cloud models. Copy `.env.example` to `.env` (kept private by `.gitignore`):

```dotenv
INTERVIEW_SIMULATOR_GGUF=models/primary/Qwen3.5-9B-Q4_K_M.gguf
INTERVIEW_SIMULATOR_WHISPER_MODEL=models/whisper/ggml-small.bin
INTERVIEW_SIMULATOR_TTS_BACKEND=auto
```

#### Local `llama-server` Auto-Detection & Shared Option A (`:8080`)

On startup and Step 2 (**Select Model**), InterviewSimulator automatically probes loopback `llama-server` endpoints in priority order—your configured `INTERVIEW_SIMULATOR_MODEL_URL`, `http://127.0.0.1:8080/v1`, and `http://127.0.0.1:8081/v1`—via `GET /props` and `GET /v1/models`:

- **Dedicated local server (`:8081`):** Run `uv run interview-simulator local-server` in one terminal to start a CPU server on `127.0.0.1:8081` (6 threads, 4,096-token context, alias `interview-local`). Use `--context-tokens 8192` (up to `16384`) for longer multi-turn coaching transcripts, or `--gpu-layers` when your native build supports GPU acceleration.
- **Option A Shared `ADKApplications` `llama-server` (`:8080`):** If you already run `EchoLearning`'s shared `llama-server` on `http://127.0.0.1:8080/v1` (serving `Qwen3.5-9B-Q6_K.gguf`), Step 2 detects it automatically (`Qwen3.5-9B-Q6_K.gguf (running on :8080)`), or you can pin it explicitly in `.env`:

```dotenv
INTERVIEW_SIMULATOR_MODEL_URL=http://127.0.0.1:8080/v1
INTERVIEW_SIMULATOR_GGUF=/Volumes/NINJA_EXT/PersonalApplications/ADKApplications/EchoLearning/models/Qwen3.5-9B-Q6_K.gguf
INTERVIEW_SIMULATOR_MODEL_NAME=qwen3.5-9b-q6_k
```

- **When no server is running:** Step 2 scans `INTERVIEW_SIMULATOR_GGUF` and `models/**/*.gguf` so installed local models remain visible with clear startup instructions.

Other useful environment variables documented in [`.env.example`](.env.example):
- `INTERVIEW_SIMULATOR_MODEL_API_KEY` — optional local `llama-server` bearer token (never commit real keys).
- `INTERVIEW_SIMULATOR_STATE_DIR` — overrides `.simulator/` for isolated testing or audit servers.

#### Local voice checks

`ggml-small.bin` must be the **multilingual `whisper.cpp` small** model, not an English-only `.en` model. On macOS, install English (`Samantha`), Japanese (`Kyoko`), and Mandarin (`Meijia`) voices in System Settings → Accessibility → Spoken Content (`say -v '?'`). Windows uses `System.Speech`; Linux supports `piper` (English/Mandarin) and `open-jtalk` (Japanese). See [the local voice setup guide](doc/installation/LOCAL_VOICE_SETUP.md).

Verify readiness in a second terminal (fast cached GGUF digest check runs in under 1 second; add `--verify-hash` to recompute multi-GB SHA-256 digests):

```sh
uv run interview-simulator doctor
uv run interview-simulator jobs
uv run interview-simulator voice-test /private/tmp/interview-en.wav --locale en
```

---

## 4. Using Cloud Providers & Ollama

### Google, OpenAI, and Anthropic setup & clear diagnostics

1. On **Select Model**, pick **Google**, **OpenAI**, or **Anthropic** and paste your API key into the password field.
2. By default, keys stay only in the running server's memory. Check **Remember on this device using the OS credential vault** only if you want macOS Keychain, Windows Credential Manager, or SecretService/KWallet to store it (keys are bound to a stable `.simulator/installation.json` ID and never transfer across copied folders).
3. Cloud HTTPS requests honor system HTTPS proxy environment variables (`trust_env=True` on fixed endpoints `generativelanguage.googleapis.com`, `api.openai.com`, `api.anthropic.com`), while loopback `llama-server` and local Ollama strictly bypass proxies (`trust_env=False`).
4. **Clear error reporting:** If a connection or generation fails, Step 2 and the status banner now report the exact cause instead of a generic fallback:
   - `AUTHENTICATION_FAILED` (including Google HTTP `400` `API_KEY_INVALID`, `API_KEY_HTTP_REFERRER_BLOCKED`, `API_KEY_IP_ADDRESS_BLOCKED`, or `SERVICE_DISABLED`) — tells you to verify the key, API enablement, or referrer/IP restrictions in Google AI Studio / provider console.
   - `RATE_LIMITED` — shows the retry cooldown delay before resuming report or coaching tasks.
   - `TIMEOUT` — explains that the request timed out (and was not automatically retried to avoid duplicate billing).
   - `PROVIDER_UNAVAILABLE` — indicates network, proxy, TLS certificate, or upstream availability issues (`HTTP 503`).

### Using Ollama (`Own computer` or `Official cloud`)

1. Install [Ollama](https://ollama.com/download) for local inference (`http://127.0.0.1:11434`), or choose **Official cloud** (`https://ollama.com`) with your Ollama API key. Arbitrary remote/private-network hosts are blocked.
2. Pull your preferred model (e.g. Qwen3.5-9B Q4_K_M or 4B Q4_K_M); the app records its exact digest and quantization. For cloud models routed through your local Ollama daemon, run `ollama signin` in your terminal first.
3. Choose a discovered model and click **Test model** to run the 9-task `ollama-tasks-v3` check (covering multilingual tasks, natural motivation wording in `en`/`ja`/`zh-Hant`, and rejection of an invented achievement). Progress displays `N / 9` with a **Stop model test** button (auto-cancels after 45s without polling or 600s total). Leave reasoning at **Provider default** unless your model explicitly supports a reasoning level.

---

## 5. Practising in the Browser & Career-Coach Workflow

Start the built-in web server (described visually in [DESIGN.md](DESIGN.md)):

```sh
uv run interview-simulator serve
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in Safari, Chrome, or Edge.

1. **Step 1 — Get started:** Select UI language (`en`, `ja`, `zh-Hant`) and continue.
2. **Step 2 — Select Model:** Confirm your auto-detected local `llama-server`, cloud provider, or Ollama model. Open **Advanced model settings** if you want separate models for question preparation, assessment, coaching, summary, or localization, or to adjust the ADK task attempt budget (`max_calls`, default `48`).
3. **Step 3 — Select Job Interview:**
   - Pick a prepared job, interview language, question flow (**Fixed practice** or **Adaptive question order**), and **Practice mode** (**Exam** vs. **Coached rehearsal**).
   - Review the **Role Strategy & Readiness Brief** card: match/partial/gap/unknown requirement pills, longitudinal progress trend across previous runs, claims needing confirmation, top recruiter concerns, and SWOT highlights.
   - Click **Pre-interview coach** to ask how to position your confirmed experience before answering a single question.
4. **Step 4 — Start Interview:** Play the greeting/question, record or type your answer (max 6,000 chars; 3 minutes / 20 MB per voice segment; **Extend recording** appends new transcripts). Use **Previous question**, **Pause interview**, **Cancel interview**, or **Restart interview** anytime.
5. **Step 5 — Review your answers:** Edit any answer before scoring starts (stale-tab edits are blocked by optimistic revisions). In rehearsal, click **Ask Coach to Review Draft** on any row for grounded inline feedback before locking answers.
6. **Step 6 — Interview report & Interactive Career-Coach Debrief:**
   - **Scores & Exports:** View topic and 5-dimension rubric bars, strengths, practice priorities, **Target-Role Alignment**, **Longitudinal Progress Delta**, and **Actionable Career-Coach Plan**. Download Markdown, standalone scrollable HTML, or print.
   - **In-app `+12` call-grant recovery:** If `CALL_BUDGET` pauses a draft report mid-scoring, click **Grant +12 calls & resume** directly in the report toolbar—no terminal restart needed.
   - **Career-Coach Debrief (`#coach-panel`):** Use quick-action buttons (*Improve lowest-scoring topic*, *Coach skipped questions*, *Address recruiter concerns*) or free-text chat. Every reply separates **Confirmed Profile Facts** (`fact_ids` / `source_ids`) from **Suggested Framing / Unverified Gaps** (tagging any unsupported metric or claim `unverified-in-personalwiki`).
   - **Career Action Plan (`#action-plan-list`):** Track coaching recommendations across `open`, `practised`, and `resolved` statuses across runs.
   - **`evidence-followups.md`:** Whenever coaching surfaces unverified experience or confirmation-needed claims, the simulator writes a non-mutating checklist to `InterviewWiki/Output/<company>/<opp>/Simulations/<run-id>/evidence-followups.md` with exact `llmwiki` and `interviewwiki` commands to verify and migrate those facts properly.
   - **Saved interviews:** Reopen completed reports or resume unfinished runs from the **Saved interviews** list at the bottom of **Step 6 — Interview report** (`cancelled` runs are hidden from the list).

---

## 6. ADK Web (`Workflow`), `InterviewWiki`, and CLI Tools

### Practise in Google ADK Web

Use one interface at a time (both share `.simulator/server.lock` on `127.0.0.1:8765`). Stop `serve` with `Ctrl+C`, then run:

```sh
uv run interview-simulator serve-adk
# Or, when configured models use cloud text:
uv run interview-simulator serve-adk --allow-cloud-text
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765), select `interview_practice` (powered by an ADK 2.10.0 `Workflow` in `agents/interview_practice/agent.py`), and type `jobs` or `start example-company/python-engineer en` (add `adaptive` for bank selection).

| ADK Web Command | What it does |
|---|---|
| `jobs` / `help` | List prepared opportunities and commands |
| `start <opp> <lang> [adaptive]` | Start a new 10-question practice run |
| `resume [RUN_ID]` / `history RUN_ID` | Resume an unfinished run or inspect saved answers |
| `retry-preparation` / `baseline` | Retry failed question prep or fall back to fixed questions |
| `skip` / `review` / `edit N <text>` | Skip, inspect, or revise answer `N` before scoring |
| `report` / `status` / `stop-report` | Generate report, check progress, or pause report work |
| `allowance` / `revise-report cloud-ok` | Grant `+12` task attempts or create a new scoring revision |
| `pause` / `cancel` / `restart` | Pause, cancel, or restart a run |

### CLI Maintenance, Backup & Recovery (Portability v2)

Stop running simulator servers before maintenance commands:

```sh
# Verify saved report manifest and SHA-256 fingerprints
uv run interview-simulator verify-run <run-id>

# Export / restore private unencrypted ZIP (Portability v2, backward-compatible with v1)
uv run interview-simulator backup /path/to/private-backup.zip
uv run interview-simulator restore /path/to/private-backup.zip

# Grant +12 attempts or create a new scoring revision from terminal
uv run interview-simulator report-allowance <run-id> --confirm
uv run interview-simulator report-revision <run-id> --confirm   # alias: revise-report

# Permanently delete one run or wipe all saved practice history
uv run interview-simulator delete-run <run-id>
uv run interview-simulator clear-history --confirm
```

- **Backup & Restore:** Portability v2 preserves SQLite Schema v4 (`17` tables including `coaching_sessions`, `coaching_turns`, `career_action_items`), ADK coaching sessions, and `evidence-followups.md`, while still restoring older Portability v1 archives. Backups exclude API keys and settings; copy `InterviewWiki/` job/wiki files separately when moving devices.
- **Reports location:** `InterviewWiki/Output/<company>/<opportunity>/Simulations/<run-id>/report.md` (with `evidence-followups.md`, manifests, and JSON exports alongside it).

---

## 7. Architecture & Monorepo Layout

```mermaid
flowchart LR
    PW["PersonalWiki (OKF v0.2, Source Authority)"] -->|"candidate migrate"| IW["InterviewWiki (Requirements, SWOT, STAR, Claim Ledger)"]
    IW -->|"Read-Only Snapshot v2 (PII Stripped)"| ENG["InterviewEngine + SQLite v4 (17 Tables)"]
    ENG -->|"single_turn"| ADK1["LocalAdk (Question Designer, Localizer, Assessor, Coach, Summary)"]
    ENG -->|"multi-turn chat + 5 read-only tools"| ADK2["CoachRuntime (ADK App + EventsCompactionConfig + Verifier)"]
    ENG --> UI["FastAPI SPA (54 Routes, Strict CSP, Variant 3 UX)"]
    ENG --> ADKW["ADK Web (Workflow Command Router)"]
```

```text
PersonalInterviewSimulator/          # Single privacy-hardened Git monorepo (main)
├── agents/interview_practice/       # ADK 2.10.0 Workflow chat agent for adk web
├── src/interview_simulator/
│   ├── engine.py                    # Shared interview, report, and coaching orchestration
│   ├── adk_runtime.py               # Durable 10-turn InterviewFlow + single-turn LocalAdk
│   ├── coach_runtime.py             # Persistent multi-turn CoachRuntime + grounding verifier
│   ├── coach_tools.py               # 5 pure read-only in-process snapshot/history tools
│   ├── providers/                   # Local detect, Google/OpenAI/Anthropic/Ollama, credentials
│   ├── questions.py / selection.py  # 10-question deck, multi-requirement & CJK adaptive selection
│   ├── coaching.py / evaluation.py  # Role Strategy Brief, 5-dimension rubric, Coaching Contract v4
│   ├── localization.py              # EN / JA / ZH-Hant localization & numeric/date guards
│   ├── storage.py                   # SQLite Schema v4 (17 tables, read-only connections)
│   ├── portability.py               # Portability v2 ZIP backup/restore & cleanup
│   ├── wiki.py                      # Read-only TOCTOU-guarded Snapshot v2 bridge to InterviewWiki
│   ├── speech.py / local_voices.py  # Local whisper.cpp ASR + macOS/Windows/Linux TTS
│   ├── report.py / report_view.py   # Markdown, nh3-sanitized HTML, progress & action-plan views
│   ├── webapp.py / security.py      # 54-route FastAPI server, strict CSP, CSRF/Origin checks
│   └── static/                      # Variant 3 Vanilla SPA + Career-Coach UI + 21 local icons
├── InterviewWiki/                   # Nested editable package (interviewwiki 0.2.1)
│   ├── src/interviewwiki/           # Candidate migration, opportunity research, Method v1 resumes
│   ├── schemas/                     # 8 JSON schemas (validated in tests & strict checks)
│   ├── templates/resume/method-v1/  # Immutable Method v1 resume template
│   ├── PersonalWiki/                # Private candidate wiki (gitignored raw/ and wiki/)
│   ├── JobDescriptions/             # Private opportunity inputs (gitignored)
│   └── Output/                      # Generated packages and Simulations/<run-id>/ (gitignored)
├── config/
│   ├── download-manifest.json       # Pinned Hugging Face models & SHA-256 checksums
│   └── model-pricing.json           # Versioned provider pricing metadata
├── scripts/                         # Cross-platform setup & local benchmark scripts
├── tests/                           # Simulator Python + Node CJS browser suites
└── doc/                             # Research plans, setup guides, and validation evidence
```

---

## 8. Clean Monorepo GitHub Sync & Offline Verification

`PersonalInterviewSimulator/` tracks both the simulator and `InterviewWiki/` source code in one clean Git repository (`main`) while `.gitignore` excludes every private or large binary directory:

- **Excluded by `.gitignore`:** `.env`, `.env.*` (except `.env.example`), `.simulator/`, `.venv/`, `InterviewWiki/.venv/`, `InterviewWiki/PersonalWiki/.venv/`, `models/`, `*.gguf`, `*.sqlite`, `*.sqlite-*`, `InterviewWiki/PersonalWiki/raw/`, `InterviewWiki/PersonalWiki/wiki/`, `InterviewWiki/PersonalWiki/.llmwiki/`, `InterviewWiki/.interviewwiki/`, `InterviewWiki/JobDescriptions/`, and `InterviewWiki/Output/`.
- **Before pushing to a new GitHub remote:** verify no private paths are tracked:

```sh
git status --short
git ls-files | rg "PersonalWiki/(raw|wiki)|Output/|JobDescriptions/|\.simulator/|\.env$|gguf|sqlite"
```

### Offline Development Checks

Run from `PersonalInterviewSimulator/` (no live models, API keys, or microphones required):

```sh
# 1. Lint & formatting (outer simulator + InterviewWiki)
.venv/bin/ruff check src agents scripts tests InterviewWiki/src InterviewWiki/tests
.venv/bin/ruff format --check src agents scripts tests

# 2. Typechecking
.venv/bin/mypy src agents
.venv/bin/mypy --config-file InterviewWiki/pyproject.toml InterviewWiki/src

# 3. Offline unit & browser-logic tests
.venv/bin/pytest -m "not model and not hardware"
InterviewWiki/.venv/bin/pytest InterviewWiki/tests
node tests/browser_state.cjs
node tests/browser_voice.cjs
```

Physical device and live-provider checks are tracked separately in [current validation and timings](doc/DURABILITY_IMPLEMENTATION_AND_VALIDATION.md), [local voice setup](doc/installation/LOCAL_VOICE_SETUP.md), and [the provider and shutdown audit](doc/PROVIDER_AND_SHUTDOWN_FIXES.md).

---

## 9. Troubleshooting

| Problem | What to check |
|---|---|
| No ready jobs | Run `uv run interview-simulator jobs`. Finish `PersonalWiki` strict review, run `interviewwiki candidate migrate`, and strictly validate & finalize the `InterviewWiki` package. |
| Setup cannot find `uv` | Install `uv` from its official guide, reopen your terminal, and rerun `--dry-run`. |
| Python setup asks for Rust or OpenSSL on Intel Mac | Run `xcode-select --install` and `brew install openssl@3 rust pkgconf`, then rerun setup. |
| Local model not detected | Start `uv run interview-simulator local-server` (port `8081`) or your shared Option A `llama-server` (`8080`), then click **Refresh models** on Step 2. Check `.env` `INTERVIEW_SIMULATOR_MODEL_URL` if using another loopback port. |
| Google API key rejected (`AUTHENTICATION_FAILED`) | Step 2 now shows the exact Google error (`API_KEY_INVALID`, `SERVICE_DISABLED`, or referrer/IP restriction). Check your key in Google AI Studio; chat subscriptions do not grant API access. |
| Network / proxy error connecting to cloud provider | Cloud HTTPS calls honor your OS/terminal proxy variables (`HTTP_PROXY`/`HTTPS_PROXY`). Check internet, VPN/proxy, or TLS certificates. |
| Voice buttons disabled or silent | Run `uv run interview-simulator doctor` and `voice-test`. Verify `ffmpeg`, `whisper-cli`, multilingual `ggml-small.bin`, and installed OS/Piper voices. Typed answers work anytime. |
| Recognition mistakes | Edit the transcript before confirming. Each recording segment is capped at 3 minutes / 20 MB; **Extend recording** appends segments, while **Record answer** replaces after transcription. Confirmed answers max out at 6,000 characters. |
| Report paused by call budget (`CALL_BUDGET`) | Click **Grant +12 calls & resume** directly in Step 6, or run `report-allowance RUN_ID --confirm` from terminal while servers are stopped. |
| Provider rate limit or outage (`429` / `503`) | Wait for the displayed cooldown and click **Resume unfinished report**. Completed scores stay saved; timeouts are never auto-retried. |
| Career Coach marks a claim `unverified-in-personalwiki` | The model mentioned a fact or number missing from your confirmed Snapshot v2. Open `Simulations/<run-id>/evidence-followups.md` to verify and add real evidence via `PersonalWiki` and `interviewwiki candidate migrate`. |
| HTTP `403` after restarting server | Reload `http://127.0.0.1:8765` so the browser picks up the new per-server `X-Interview-Token`. |
| Second interface will not start | Stop the other server (`serve` or `serve-adk`) with `Ctrl+C`; `.simulator/server.lock` enforces one writer at a time. |
| Ollama model blocked | Run `ollama signin` for cloud models via a local daemon, leave reasoning at **Provider default**, and run **Test model** (`9/9` checks). |

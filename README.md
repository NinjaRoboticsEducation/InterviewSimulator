<a id="english"></a><a id="en"></a>
# 🎤 PersonalInterviewSimulator — Your Private AI Interview Coach
> **Rehearse real job interviews with your own confirmed career story. English, Japanese, or Traditional Chinese. Practise on your own computer, with your voice kept private.**

[![Google ADK 2.x](https://img.shields.io/badge/Google_ADK-2.10.0-4285F4?style=flat-square&logo=google)](https://github.com/google/adk-python)
[![Local Inference](https://img.shields.io/badge/Text_AI-Local_or_Cloud-00C853?style=flat-square)](https://github.com/ggml-org/llama.cpp)
[![Local Speech](https://img.shields.io/badge/Speech-100%25_On--Device-FF6F00?style=flat-square)](https://github.com/ggml-org/whisper.cpp)
[![Languages](https://img.shields.io/badge/Languages-EN_%7C_JA_%7C_ZH--Hant-8E24AA?style=flat-square)](#step-1-get-started)
[![Loopback Only](https://img.shields.io/badge/Network-127.0.0.1_Only-1976D2?style=flat-square)](#21-runs-privately-on-your-computer)
[![License](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)

---

## 📑 Table of Contents

- [Part 1: What is PersonalInterviewSimulator?](#part-1-what-is-personalinterviewsimulator)
  - [1.1 What This App Does](#11-what-this-app-does)
  - [1.2 How the Three Parts Work Together](#12-how-the-three-parts-work-together)
  - [1.3 How the App Keeps Feedback Honest](#13-how-the-app-keeps-feedback-honest)
- [Part 2: Privacy & Data Safety](#part-2-privacy--data-safety)
  - [2.1 Runs Privately on Your Computer](#21-runs-privately-on-your-computer)
  - [2.2 Voice Privacy](#22-voice-privacy)
  - [2.3 Automatic Personal Info Removal](#23-automatic-personal-info-removal)
  - [2.4 Cloud Consent & Password Safety](#24-cloud-consent--password-safety)
- [Part 3: Getting Started (One-Time Setup)](#part-3-getting-started-one-time-setup)
  - [3.1 Choosing Your Setup Profile](#31-choosing-your-setup-profile)
  - [3.2 Running the Guided Installer](#32-running-the-guided-installer)
  - [3.3 Before Your First Practice Session](#33-before-your-first-practice-session)
- [Part 4: Opening the App](#part-4-opening-the-app)
  - [4.1 Launching the Browser App (Recommended)](#41-launching-the-browser-app-recommended)
  - [4.2 Alternative: Chat Mode](#42-alternative-chat-mode)
  - [4.3 Shutting Down](#43-shutting-down)
- [Part 5: Step-by-Step Guide — The 6-Step Practice Flow](#part-5-step-by-step-guide--the-6-step-practice-flow)
  - [Step 1: Get Started](#step-1-get-started)
  - [Step 2: Select Model](#step-2-select-model)
  - [Step 3: Select Job Interview & Pre-Interview Prep](#step-3-select-job-interview--pre-interview-prep)
  - [Step 4: Start Interview (10 Questions)](#step-4-start-interview-10-questions)
  - [Step 5: Review Your Answers](#step-5-review-your-answers)
  - [Step 6: Interview Report & Career-Coach Debrief](#step-6-interview-report--career-coach-debrief)
- [Part 6: Managing Your History & Backups](#part-6-managing-your-history--backups)
  - [6.1 Reviewing Past Practice Sessions](#61-reviewing-past-practice-sessions)
  - [6.2 Backing Up & Moving to Another Computer](#62-backing-up--moving-to-another-computer)
  - [6.3 Deleting Data](#63-deleting-data)
- [Part 7: Limits, Messages & Troubleshooting](#part-7-limits-messages--troubleshooting)
  - [7.1 Input & Recording Limits](#71-input--recording-limits)
  - [7.2 Why a Report Shows a "DRAFT" Banner](#72-why-a-report-shows-a-draft-banner)
  - [7.3 Pauses, Usage Caps & Connection Errors](#73-pauses-usage-caps--connection-errors)
  - [7.4 Recovering After an Unexpected Close](#74-recovering-after-an-unexpected-close)
  - [7.5 Quick Troubleshooting Table](#75-quick-troubleshooting-table)
- [Part 8: Plain-Language Glossary](#part-8-plain-language-glossary)
- [License & Acknowledgments](#license--acknowledgments)

---

# Part 1: What is PersonalInterviewSimulator?

## 1.1 What This App Does

Job interviews are stressful, and practising alone is hard. Did your answer actually address the question? Did you mention your strongest project? Would a recruiter worry about a gap in your experience?

**PersonalInterviewSimulator** is a private **mock interview and AI career-coaching app** that runs on your own computer. You choose a real job you are applying for, answer **ten interview questions** by typing or speaking, and then receive:

- A **score** for every answer, with clear feedback.
- **Ten personalised example answers** built only from your confirmed experience.
- A **career-coach chat** to talk through weak spots and build a practice plan.

Interviews can run in **English**, **Japanese**, or **Traditional Chinese** (with Mandarin speech).

```text
┌──────────────────────────────────────────────────────────────────────┐
│               WHY CHOOSE PERSONALINTERVIEWSIMULATOR?                 │
├──────────────────────────────────────────────────────────────────────┤
│  🔒 Private by design   Runs on your computer; voice never leaves.   │
│  🎯 Job-specific        Questions built from a real job posting.     │
│  🧾 Honest feedback     Uses only your confirmed career facts.       │
│  🗣️ Speak or type       Local speech-to-text and spoken questions.   │
│  🌏 Three languages     English, Japanese, Traditional Chinese.      │
│  🧑‍🏫 Career coach        Debrief chat plus a personal action plan.    │
└──────────────────────────────────────────────────────────────────────┘
```

## 1.2 How the Three Parts Work Together

PersonalInterviewSimulator is really three tools that hand work to one another. An everyday analogy helps:

| Part | Everyday Analogy | What It Does |
|:---|:---|:---|
| 📔 **PersonalWiki** | Your **private career journal** | Holds your résumé, notes, and portfolio, turned into a set of **confirmed facts** that you have reviewed. Only reviewed facts can be used in practice. |
| 📁 **InterviewWiki** | Your **job prep folder** | Takes **one job posting** and turns it into a tailored study package: company research, a job-match analysis, likely interview questions with answer plans, and a **bilingual résumé**. |
| 🎙️ **PersonalInterviewSimulator** | Your **practice room** | Runs the mock interview, listens to your answers, scores them, and coaches you, using the journal and the prep folder. |

```mermaid
flowchart LR
    A["📔 PersonalWiki\nYour career journal\n(confirmed facts)"] --> B["📁 InterviewWiki\nYour job prep folder\n(one job = one package)"]
    J["📄 Job posting +\ncompany research"] --> B
    B --> C["🎙️ PersonalInterviewSimulator\nYour practice room"]
    A --> C
    C --> D["📊 Scores, example answers\n& coaching report"]
```

**In plain English:**
1. **Fill your journal once** — Add your résumé and career notes to PersonalWiki and review them. Repeat only when your background changes.
2. **Prepare each job** — In InterviewWiki, register a job posting and complete its study package.
3. **Practise** — Open the simulator, pick the job, and answer ten questions.
4. **Improve** — Read your report, chat with the coach, and practise again.

> [!NOTE]
> The simulator **reads** your journal and prep folder; it never edits them. Each practice run keeps its own separate report under that job.

## 1.3 How the App Keeps Feedback Honest

A coach that invents achievements for you is worse than no coach at all, because you could repeat a false claim in a real interview. So the app follows two strict rules:

- ✅ **Only your confirmed facts are used.** Example answers and coaching are built from facts you reviewed in PersonalWiki. The app **never invents achievements, numbers, or results**. If a detail is missing, it is listed separately as something for you to verify rather than slipped into your answer.
- ✅ **Scores describe this session only.** Your practice score reflects **what you said in that practice run**. It is **not** a prediction of whether you will be hired.

> [!IMPORTANT]
> Always check an example answer against your real experience before using it in an interview. The app shows you what is confirmed and what is only a suggestion (see [Confirmed Facts vs. Suggested Framing](#understanding-confirmed-facts-vs-suggested-framing)).

---

# Part 2: Privacy & Data Safety

## 2.1 Runs Privately on Your Computer

The app runs as a small web server that listens **only on your own computer** at `http://127.0.0.1:8765`. The address `127.0.0.1` (called *loopback*) means "this computer only". Other devices on your Wi-Fi and the wider internet cannot reach it.

Your practice history, reports, and settings are saved in private folders inside the project (`.simulator/` and `InterviewWiki/Output/`).

## 2.2 Voice Privacy

🎙️ **Microphone recording, speech-to-text, and spoken question playback always stay 100% on your computer**, even when you choose a cloud AI for the text feedback.

- **Speech-to-text** uses *whisper.cpp*, a speech-recognition program that runs on your machine.
- **Spoken questions** use your computer's built-in voices (macOS, Windows) or local voice programs (Linux).
- Recordings are temporary and are only used to produce the transcript you review.

## 2.3 Automatic Personal Info Removal

Before any AI (local or cloud) sees your background, the app automatically **strips your contact details** from the résumé information it uses:

```text
   Removed before AI sees it:  📧 email  📞 phone  🌐 website
                               💼 LinkedIn  ▶️ YouTube  🖼️ photo
```

The AI still sees what it needs to coach you (your experience, skills, and projects), just not how to contact you.

## 2.4 Cloud Consent & Password Safety

You can use a **cloud AI** (Google, OpenAI, Anthropic, or Ollama's official cloud) for text tasks such as scoring and coaching. When you do:

- 🛑 **The app asks your permission first.** Before an interview starts, you must tick a box confirming you agree to send selected job/profile facts and your confirmed answer text to the providers shown. Audio is never sent.
- 🔑 **API keys stay protected.** An *API key* is a secret password that lets the app use your cloud AI account. By default, the key is kept **only in the running app's memory** and forgotten when you stop it. If you tick **"Remember on this device using the OS credential vault"**, it is stored in your computer's built-in password vault (*OS keyring*): macOS Keychain, Windows Credential Manager, or a Linux secret service.
- 🚫 Keys are **never** saved in the browser, written into reports, or included in backups. Insecure plain-text password storage is refused.

> [!WARNING]
> Your computer's password vault protects keys from other people, but **not** from other programs running under your own user account. Use the app on a computer and account you trust.

---

# Part 3: Getting Started (One-Time Setup)

## 3.1 Choosing Your Setup Profile

The installer offers **four profiles**. Your choice decides where the AI "thinking" (text) and the voice features run.

| Profile | Text AI runs… | Voice features | Privacy | Speed on older computers | Internet needed for practice? |
|:---|:---|:---|:---|:---|:---|
| ☁️ **Cloud Text** (`cloud-text`) | Cloud provider | Optional (typing works) | Text goes to cloud with consent | ⚡ Fast | Yes |
| ☁️🎙️ **Cloud + Local Voice** (`cloud-local-voice`) | Cloud provider | ✅ Installed locally | Text to cloud; voice stays local | ⚡ Fast | Yes |
| 💻 **Local Text** (`local-text`) | Your computer | Optional (typing works) | 🔒 Fully local | 🐢 Slower (minutes per report) | No |
| 💻🎙️ **Local Voice** (`local-voice`) | Your computer | ✅ Installed locally | 🔒 Fully local | 🐢 Slower (minutes per report) | No |

```text
┌───────────────────────────────────────────────────────────────────────┐
│  WHAT MATTERS MOST TO YOU?            →  SUGGESTED PROFILE            │
├───────────────────────────────────────────────────────────────────────┤
│  Maximum privacy + speaking practice  →  Local Voice ⭐               │
│  Maximum privacy, typing only         →  Local Text                   │
│  Speed + speaking practice            →  Cloud + Local Voice          │
│  Quickest setup, typing only          →  Cloud Text                   │
└───────────────────────────────────────────────────────────────────────┘
```

### Computer Requirements

| Requirement | Details |
|:---|:---|
| **Reference computer** | 2018 Mac mini, 6-core Intel Core i5, **32 GB RAM**, macOS Sequoia (all local checks were run here) |
| **Newer Mac** | Apple Silicon with 16 GB+ RAM is a reasonable start; 32 GB gives more room |
| **Windows / Linux PC** | A conservative local setup uses 32 GB RAM. Voice features on these systems still need your own hands-on check |
| **Free disk space** | At least **10 GB** for the local AI model, speech model, and app environments, plus room for your files |
| **Local AI model** | **Qwen3.5-9B Q4_K_M** (best quality) or **Qwen3.5-4B Q4_K_M** (faster) |

> [!TIP]
> **Cloud-only text?** If every text task uses a cloud AI, you don't need to download the local Qwen model or run a local AI server at all.

## 3.2 Running the Guided Installer

### Step 1: Install the basics

Install **[Git](https://git-scm.com/downloads)** (downloads the project) and **[uv](https://docs.astral.sh/uv/getting-started/installation/)** (sets up Python for you). On a Mac, **[Homebrew](https://brew.sh/)** lets the installer add speech and AI tools automatically.

> [!NOTE]
> **What is "Terminal"?**
> Terminal is a built-in app where you type commands. On a Mac, press `Cmd + Space`, type "Terminal", and press Enter. On Windows, use **PowerShell**.

### Step 2: Download the project

```bash
git clone https://github.com/NinjaRoboticsEducation/InterviewSimulator.git
cd InterviewSimulator
```

> [!IMPORTANT]
> **Intel Mac only:** install Apple's developer tools and two build helpers first, even for cloud text:
> ```bash
> xcode-select --install
> brew install openssl@3 rust pkgconf
> ```

### Step 3: Preview, then install

**Mac / Linux**: preview first (nothing is changed), then install your chosen profile:

```bash
sh scripts/setup.sh --profile local-voice --model 9b --dry-run
sh scripts/setup.sh --profile local-voice --model 9b --install-native
```

**Windows PowerShell:**

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -Profile local-voice -Model 9b -DryRun
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1 -Profile local-voice -Model 9b -InstallNative
```

Swap `local-voice` for your profile, and `9b` for `4b` if you want the faster model. For cloud text only: `sh scripts/setup.sh --profile cloud-text`.

**What the installer does for you:**
- Installs Python 3.13 and the three app environments.
- Downloads only the models your profile needs, and checks each file's fingerprint (*SHA-256 checksum*) so a damaged download is rejected.
- Creates your private settings file (`.env`) **only if it doesn't exist**. Your existing settings are never overwritten.
- Resumes interrupted downloads.

> [!TIP]
> **Exit code 2** means Python setup finished, but some speech/AI tools are still missing. Rerun with `--install-native`, or see the [voice setup guide](doc/installation/LOCAL_VOICE_SETUP.md).

### Step 4: Run the health check and voice check

```bash
uv run interview-simulator doctor
uv run interview-simulator voice-test /private/tmp/interview-en.wav --locale en
```

- **`doctor`** is a quick health check. It reports which models, speech tools, and voices are ready.
- **`voice-test`** creates a short spoken sample. Play the file to confirm you hear the right voice. Repeat with `--locale ja` and `--locale zh-Hant`. (On Windows, use a path like `C:\Temp\interview-en.wav`.)

> [!NOTE]
> **Mac voices:** install English, Japanese, and Mandarin voices in **System Settings → Accessibility → Spoken Content**. The app prefers *Samantha*, *Kyoko*, and *Meijia* when available. Missing voices only disable speaking; typing always works.

## 3.3 Before Your First Practice Session

### ✅ Make sure your job package is finalized

A job only appears in the app after both of these are done:

1. **PersonalWiki** is reviewed (see [PersonalWiki/AGENTS.md](InterviewWiki/PersonalWiki/AGENTS.md)).
2. **InterviewWiki** has a **finalized** package for that job (see [InterviewWiki/README.md](InterviewWiki/README.md)), ending with:
   ```bash
   uv run interviewwiki task validate <company>/<job> --kind full-package --strict
   uv run interviewwiki task finalize <company>/<job> --kind full-package
   ```

Check which jobs are ready from the project folder:

```bash
uv run interview-simulator jobs
```

Each job shows **ready**, or a plain explanation of what is still missing.

### 💻 Start the local AI server (only for offline practice)

If you use **Local Text** or **Local Voice**, open a separate Terminal window in the project folder and run:

```bash
uv run interview-simulator local-server
```

Leave this window open while you practise. By default it runs on `127.0.0.1:8081`. Skip this step if all your text tasks use a cloud AI.

> [!TIP]
> **Already running another local AI server?** You can point the app at any local llama.cpp server by setting `INTERVIEW_SIMULATOR_MODEL_URL` (ending in `/v1`) and `INTERVIEW_SIMULATOR_GGUF` in `.env`. In this workspace, the app is set up to share EchoLearning's server at `http://127.0.0.1:8080/v1`. If you stop EchoLearning, local AI scoring here stops too.

---

# Part 4: Opening the App

## 4.1 Launching the Browser App (Recommended)

From the project folder, run:

```bash
uv run interview-simulator serve
```

Then open **[http://127.0.0.1:8765](http://127.0.0.1:8765)** in Safari, Chrome, or Edge. 🎉

```mermaid
flowchart LR
    A["💻 (Optional) Start\nlocal AI server"] --> B["▶️ uv run\ninterview-simulator serve"]
    B --> C["🌐 Open\n127.0.0.1:8765"]
    C --> D["🎤 Start practising!"]
```

## 4.2 Alternative: Chat Mode

There is also a **typed chat** version built on Google's *ADK Web Chat*. It suits people who prefer typing commands such as `jobs`, `start`, `review`, and `report`:

```bash
uv run interview-simulator serve-adk
```

Open the same address, select `interview_practice`, and type `jobs` to begin. Add `--allow-cloud-text` if your saved settings use a cloud AI.

> [!IMPORTANT]
> **Only one mode can run at a time.** Both modes share the same saved interviews, so the app lets only one of them open your data at once. This prevents two windows from overwriting each other. Stop one (Ctrl+C) before starting the other. The microphone and spoken questions are only available in the browser app.

## 4.3 Shutting Down

- **Browser app or chat mode:** click into the Terminal window running it and press **`Ctrl+C`**. The app waits up to five seconds for active work to finish, saves completed scores, cancels unfinished work, and releases your data cleanly.
- **Local AI server:** press **`Ctrl+C`** in its own Terminal window too. Stopping the app does not stop the AI server.

---

# Part 5: Step-by-Step Guide — The 6-Step Practice Flow

The left-hand rail shows six steps. You move through them in order:

```mermaid
flowchart LR
    S1["1️⃣ Get Started"] --> S2["2️⃣ Select Model"]
    S2 --> S3["3️⃣ Select Job\nInterview"]
    S3 --> S4["4️⃣ Start Interview\n(10 questions)"]
    S4 --> S5["5️⃣ Review Your\nAnswers"]
    S5 --> S6["6️⃣ Interview Report\n& Coach Debrief"]
    S6 -->|"Practice again"| S3
```

> [!NOTE]
> While an interview is open, Steps 1–3 are locked so settings can't change mid-interview. Finish or cancel the interview to unlock them.

## Step 1: Get Started

1. Choose your **Interface language** (the language of buttons and messages): English, 日本語, or 繁體中文.
2. Read the short introduction, then click **Continue to Select Model**.

You'll choose the **interview language** (the language of questions, speech, coaching, and your report) in Step 3. The two are separate. For example, you can use English buttons for a Japanese interview.

| Interview language | Questions & report | Speech |
|:---|:---|:---|
| **English** | English | English |
| **日本語** | Japanese | Japanese |
| **繁體中文 / Mandarin** | Traditional Chinese | Mandarin |

## Step 2: Select Model

This is where you pick the AI "engine" that scores and coaches your answers.

### Pick an AI engine

| Option | How to Set It Up |
|:---|:---|
| 💻 **Local model (default)** | Uses a local AI server on your computer. The app **auto-detects** running servers (checking your configured address, port `8080`, and port `8081`) and shows *"Local llama.cpp server detected and running."* |
| 🦙 **Ollama** | Pick **Own computer** (`http://127.0.0.1:11434`) or **Official cloud** (`https://ollama.com`), enter an API key if using the cloud, and click **Check key and load models**. (For cloud models via your local Ollama, run `ollama signin` first.) |
| ☁️ **Google / OpenAI / Anthropic** | Paste your **Provider API key**, then click **Check key and load models**. The app lists the models your account can use. |

Then pick one **Text model** for everything, or open **Advanced model settings** to choose a different model for each task (question preparation, answer evaluation, career coaching, overall summary, and question localization).

### Model checks and cost notices

- 🧪 **Test model (may incur charges):** models the app doesn't already know must pass a quick practice check before you can save them. A pass confirms the model replies in the right format; it does **not** guarantee coaching quality. Ollama models run a nine-part check with a progress counter and a **Stop model test** button.
- 💰 **Costs & "pricing unverified":** cloud charges depend on your provider and model, and **a timed-out request may still be billed**. When the app has verified rate data for a cloud model, it saves a rough cost estimate in the run's records; otherwise it marks the request **`pricing unverified`** and skips the estimate. Your provider's bill is always the final word.
- 🔢 **Maximum ADK task attempts per run** (default 48) caps how many AI calls one practice run may make, including repairs, which keeps costs predictable.

Click **Save models and choose a job** when you're ready.

## Step 3: Select Job Interview & Pre-Interview Prep

### Pick your target job

1. Choose a **Prepared job opportunity** from the list (only finalized jobs appear).
2. Choose the **Interview language**.
3. Choose the **Question flow**:
   - **Fixed practice:** a standard order that starts with your self-introduction.
   - **Adaptive question order:** picks from questions you've seen before for **this same job**, while keeping the same topic balance. If there aren't enough past questions, it uses the fixed order.

### Choose Exam or Coached mode

| Mode | What You Get |
|:---|:---|
| 📝 **Exam** | A realistic test. Reference answers and answer hints are **hidden** during the interview. All ten answers are scored after you submit. |
| 🧑‍🏫 **Coached rehearsal** | Focuses on **role-strategy guidance** for the job, without changing how answers are scored. |

> [!NOTE]
> **Current version:** the interview itself always runs as an **Exam**, so reference answers and hints stay hidden even if you choose Coached rehearsal. The coaching happens around the interview instead: the **Role Strategy Brief** and **Pre-Interview Coach** before it, **Ask Coach to Review Draft** during review, and the **Career-Coach Debrief** afterwards.

### Read your Role Strategy Brief

When you pick a job, a **Role strategy & readiness brief** card appears. Think of it as a one-page cheat sheet:

```text
┌────────────────────────────────────────────────────────────────────┐
│  ROLE STRATEGY & READINESS BRIEF                ⚠ 2 claims need    │
│                                                    confirmation    │
├────────────────────────────────────────────────────────────────────┤
│  Past completed runs: 3 · Latest score: 72.5/100 (+6.0)            │
│                                                                    │
│  Job match:  [Match: 6]  [Partial: 3]  [Gap: 2]  [Unknown: 1]      │
│                                                                    │
│  Recruiter concerns            SWOT highlights                     │
│  • Limited team-lead history   • Strength: …    • Weakness: …      │
│  • …                           • Opportunity: … • Threat: …        │
│                                                                    │
│  [ Pre-interview coach ]                                           │
└────────────────────────────────────────────────────────────────────┘
```

- **Job match summary:** how many job requirements your confirmed facts **match**, **partially** match, show a **gap**, or are **unknown**.
- **Strengths/weaknesses (SWOT highlights):** your top Strength, Weakness, Opportunity, and Threat for this role.
- **Recruiter concerns:** worries a hiring manager might raise, so you can prepare honest answers.
- **Facts to confirm:** the *"N claims need confirmation"* badge counts résumé statements you still need to verify in your career journal.
- **Progress:** if you've practised this job before, your number of past runs and latest score appear here.

### Warm up with the Pre-Interview Coach

Click **Pre-interview coach** to open a small chat. Ask things like *"How should I position my project experience for this role?"* and click **Ask coach**. The coach answers using only your confirmed facts.

### Before you begin

The **Before you begin** card shows voice readiness and which AI providers will receive text. If any cloud AI is involved, tick the **consent box**. Then click **Start practice** (or **Resume saved practice** for an unfinished interview).

## Step 4: Start Interview (10 Questions)

### How the questions are organised

Every interview has **ten scored questions, two in each of five topics**, plus an opening greeting and a closing:

| Topic | Questions | What It Explores |
|:---|:---:|:---|
| 👤 **Personal** | 2 | Your introduction and the experience that best fits this role |
| 💼 **Professionalism** | 2 | Prioritising work, handling difficult conversations |
| 🗂️ **Portfolio** | 2 | Projects you're proud of and your personal contribution |
| 🎯 **Role** | 2 | How you'd handle this job's key requirements and trade-offs |
| 🏢 **Company** | 2 | Why this company, and what you'd want to learn about it |

### Answering

```mermaid
flowchart TD
    Q["❓ Question appears\n(▶ Play question to hear it)"] --> C{"How will you answer?"}
    C -->|"⌨️ Type"| T["Type your answer\n(up to 6,000 characters)"]
    C -->|"🎙️ Speak"| R["Record answer\n(up to 3 min / 20 MB per clip)"]
    R --> X["Review & correct\nthe transcript"]
    X -->|"Need more time?"| E["Extend recording\n(adds another clip)"]
    E --> X
    T --> OK["✅ Confirm answer"]
    X --> OK
    OK --> N["➡️ Next question"]
```

- **Typing:** write your answer in the box (up to **6,000 characters**; a counter shows your length).
- **Speaking:** click **Record answer**, speak, then **Stop recording**. A countdown shows the remaining time for this clip. Your speech becomes text you can **correct before confirming**.
  - **Extend recording** adds another clip to the end of your edited answer.
  - **Record answer** again replaces the text, but only once the new recording has been transcribed successfully.
- Click **Confirm answer** to save and move on. A save badge confirms your answer is stored.

### Pausing, skipping, or resuming safely

| Button | What It Does |
|:---|:---|
| **Skip question** | Records an intentional skip (scores zero, but still gets a coaching example) |
| **Previous question** / **Return to current question** | Look back at earlier answers, then jump back |
| **Pause interview** | Saves everything; **Resume practice** continues later |
| **Cancel interview** | Stops this run but keeps it in your history |
| **Restart interview** | Starts a fresh run for the same job |

> [!TIP]
> Every confirmed answer is saved immediately. Closing the browser or reloading the page won't lose it, but the app **never resumes automatically**. Open **6. Interview report** and click **Resume interview** under *Saved interviews* (or **Resume saved practice** in Step 3).

## Step 5: Review Your Answers

After the tenth answer (or any time via **Review answers**), the **Review before scoring** list shows every question and answer.

- ✏️ **Edit any answer** or voice transcript before grading. Your original version is kept, and the question order doesn't change.
- 🧑‍🏫 **Ask Coach to Review Draft:** click it next to any answer for quick inline advice, based on your confirmed facts, on how to strengthen it.
- 🔒 When you click **Generate report**, your final answers are **locked** so scores always match what you submitted.

> [!NOTE]
> Using two browser tabs? If one tab tries to save an older version over newer work, the app rejects it so nothing is overwritten. Reload and keep one editing tab.

## Step 6: Interview Report & Career-Coach Debrief

### Reading your scores

Each answer is scored on **five skills**, each from **0 to 4**, and the app combines them into an **overall score out of 100**. The weight of each skill depends on the question's topic.

```text
┌────────────────────────────────────────────────────────────────────────┐
│                     YOUR INTERVIEW SCORECARD                           │
├────────────────────────────────────────────────────────────────────────┤
│  🎯 Relevance     Did you answer the question that was asked?          │
│  🔍 Specificity   Did you give concrete examples, not generalities?    │
│  🧠 Reasoning     Did you explain why you made your choices?           │
│  💬 Clarity       Was your answer easy to follow?                      │
│  🪞 Reflection    Did you show what you learned or would improve?      │
├────────────────────────────────────────────────────────────────────────┤
│  📊 Topic and skill score bars · 💪 Strengths · 📌 Practice priorities │
│  ✍️ 10 personalised example answers (from confirmed facts only)        │
└────────────────────────────────────────────────────────────────────────┘
```

Every piece of feedback quotes your **exact words**, so you can see what the score is based on.

The report screen shows progress while it works, for example *"7/10 scored · 6/10 examples ready"*. Slow computers can take several minutes per answer. Click **Stop report work** at any time; completed scores are kept, and **Resume unfinished report** finishes only what's missing.

### Chatting with the Career-Coach Debrief

Below the report, the **Career-coach debrief** panel lets you discuss your results. Start with a quick button or type your own question:

| Quick Button | What the Coach Does |
|:---|:---|
| **Improve lowest-scoring topic** | Focuses on your weakest area and how to strengthen it |
| **Coach skipped questions** | Helps you build answers for questions you skipped |
| **Address recruiter concerns** | Prepares honest responses to likely hiring-manager worries |

Click **Stop coach** to interrupt a long reply.

### Understanding Confirmed Facts vs. Suggested Framing

Each coach reply is split into two clearly labelled columns:

| Column | What It Contains | Can You Say It in an Interview? |
|:---|:---|:---|
| ✅ **Confirmed profile facts** | Facts from your reviewed career journal and company research, each with its reference code | Yes. These are verified |
| 💡 **Suggested framing & unverified gaps** | Ways to phrase your story, plus details the coach thinks would help | Only after you check them |

Any detail not yet in your career journal carries a red **`unverified-in-personalwiki`** badge. Treat it as a reminder to confirm the fact (and add it to PersonalWiki if it's true) before using it. Whenever coaching flags unverified details or claims needing confirmation, the app also saves a handy `evidence-followups.md` checklist in that run's folder so you can update your journal later.

### Tracking next steps in the Career Action Plan

As you chat, the coach can add tasks to your **Career action plan** checklist. Mark each item as **open → practised → resolved** to track your progress between practice runs.

### Downloading or printing your report

| Button | Result |
|:---|:---|
| **Download HTML** | A clean, standalone web page you can open anywhere, no app needed |
| **Download Markdown** | A plain-text version for notes or editing |
| **Print report** | Prints, or saves as PDF using your browser's print dialog |
| **Practice again** | Starts a new run for practice; your earlier reports stay saved |

Reports are also saved automatically to `InterviewWiki/Output/<company>/<job>/Simulations/<run-id>/`.

---

# Part 6: Managing Your History & Backups

## 6.1 Reviewing Past Practice Sessions

- Open **6. Interview report** and scroll to **Saved interviews** to reopen any earlier report (**View report** / **View draft**), or click **Resume interview** on an unfinished one. (Cancelled interviews are hidden there but remain stored.)
- Compare your progress in the **Role Strategy Brief** (Step 3), which shows past completed runs, your latest score, and the change since last time.
- To check that a saved report hasn't been altered, run `uv run interview-simulator verify-run <run-id>`.

## 6.2 Backing Up & Moving to Another Computer

> [!IMPORTANT]
> **Stop the app first** (Ctrl+C) before backing up, restoring, or deleting. These commands refuse to run while the app is open.

```bash
uv run interview-simulator backup /path/to/private-backup.zip
uv run interview-simulator restore /path/to/private-backup.zip
```

| Included in the backup ✅ | Not included 🚫 |
|:---|:---|
| Interview history database and coaching sessions | API keys and saved-password metadata |
| Every practice run's report folder | Local model settings and `.env` |
| A fingerprint list to detect damage | Your PersonalWiki / InterviewWiki files (copy these separately) |
| | AI models and Python environments (reinstall on the new computer) |

- The backup is a **private but unencrypted ZIP**. Store it somewhere safe.
- **Restore** only works into an empty installation and never overwrites existing runs.
- On the new computer, run the installer again and **reconnect your cloud accounts**. Saved keys are tied to the original installation on purpose.

## 6.3 Deleting Data

| What You Want | Command (app stopped) |
|:---|:---|
| Remove **one** practice run | `uv run interview-simulator delete-run <run-id>` |
| **Securely wipe all** saved history | `uv run interview-simulator clear-history --confirm` |

`clear-history` permanently erases interviews, answers, reports, coaching chats, learned questions, translation caches, and history backups, using secure deletion. It **keeps** your PersonalWiki, job packages, models, and provider settings.

> [!CAUTION]
> Deletion cannot be undone. Make a backup first if you might want those answers again.

---

# Part 7: Limits, Messages & Troubleshooting

## 7.1 Input & Recording Limits

| Limit | Value | What Happens If Exceeded |
|:---|:---|:---|
| Typed / confirmed answer | **6,000 characters** | Your full draft stays visible so you can shorten it before confirming |
| One recording clip | **3 minutes** | Use **Extend recording** to add another clip |
| One audio upload | **20 MB** | The clip is rejected; record a shorter one |

## 7.2 Why a Report Shows a "DRAFT" Banner

A report is only **Final** when **all 10 answers are scored** *and* **all 10 personalised example answers are validated**. Until then you'll see a banner such as:

> **DRAFT — 8/10 scored; 7/10 validated examples ready. Resume missing work before this report is final.**

Draft downloads are named `interview-report-draft`. Click **Resume unfinished report** to complete only the missing parts. Finished scores are never recalculated. (Skipped questions still score zero but get an example answer.)

## 7.3 Pauses, Usage Caps & Connection Errors

### Call-budget pause: "Grant +12 calls & resume"

Each run has a safety cap on AI calls (see [Step 2](#model-checks-and-cost-notices)). If report work reaches that cap, it **pauses** and a **Grant +12 calls & resume** button appears on the report screen. Click it to allow twelve more attempts and continue automatically.

> [!WARNING]
> Extra calls to a cloud AI may be billed. Terminal alternative (app stopped): `uv run interview-simulator report-allowance <run-id> --confirm`.

### Common messages

| Message / Situation | What It Means | What to Do |
|:---|:---|:---|
| **Temporarily unavailable (HTTP 503)** | The cloud AI is busy or overloaded | Retry shortly, or switch to a local model or another provider. Your saved work is kept |
| **Rate limit reached** | You've hit the provider's speed or quota limit | Wait for the displayed delay, check your account, then resume |
| **Authentication failed** | The API key is wrong or lacks permission | Check the key and reconnect |
| **Password vault prompt / vault unavailable** | Your computer is asking to unlock its password vault | Allow access, or use a session-only key (untick "Remember") |
| **Copied project can't find saved keys** | Expected: keys are tied to the original installation | Reconnect your cloud account |
| **"Open the simulator locally and reload the page." (HTTP 403)** | The app was restarted and the page's session token changed | Reload `http://127.0.0.1:8765` |

## 7.4 Recovering After an Unexpected Close

If your computer sleeps, crashes, or the app closes unexpectedly:

1. **Confirmed answers are safe.** Each one is saved the moment you confirm it.
2. **Interrupted work is marked, not lost.** On the next start, the app marks unfinished report work or question preparation as *interrupted*, so nothing is left half-done.
3. **Scores are protected.** A saved score is never overwritten.
4. **You stay in control.** The app opens on a clean start screen. Go to **Saved interviews** and click **Resume interview** (or **Resume unfinished report**) yourself.

If question preparation failed, choose **Retry preparation** or **Use native fixed questions** (standard questions with less personalisation).

## 7.5 Quick Troubleshooting Table

| Problem | What to Check |
|:---|:---|
| No jobs in the list | Run `uv run interview-simulator jobs`. Finish PersonalWiki review and **finalize** the InterviewWiki package |
| "No running local llama.cpp server detected" | Start `uv run interview-simulator local-server`, or choose a cloud provider |
| Voice buttons missing or silent | Run `doctor` and `voice-test`; install system voices; restart the app. Typing still works |
| Microphone doesn't start | Allow the microphone for `127.0.0.1` in your browser **and** your OS privacy settings |
| Second mode won't start | The other mode is still running. Stop it with Ctrl+C |
| Earlier answer is read-only | Scoring has started. Practise again in a new run to change answers |
| Report is very slow | Normal on older Intel computers using local AI. Check progress; stop and resume any time |

For deeper setup and voice details, see the [local voice setup guide](doc/installation/LOCAL_VOICE_SETUP.md) and the original [README.md](README.md).

---

# Part 8: Plain-Language Glossary

| Term | What It Means |
|:---|:---|
| **PersonalWiki** | Your private career journal: résumé, notes, and portfolio turned into facts you've reviewed and confirmed |
| **InterviewWiki** | Your job prep folder: turns one job posting into a study package (research, match analysis, questions, bilingual résumé) |
| **Snapshot** | A frozen copy of your confirmed facts and job package, taken when an interview starts, so later edits can't change a run in progress |
| **Exam vs. Coached Mode** | *Exam* is a realistic test with hints hidden. *Coached rehearsal* focuses on role-strategy guidance. In this version, interviews always run as Exam |
| **Role Strategy Brief** | A one-page summary of how well you match the job, your strengths/weaknesses, likely recruiter concerns, and facts you still need to confirm |
| **Local AI vs. Cloud AI** | *Local AI* runs on your own computer (fully private, slower). *Cloud AI* runs on a company's servers (faster, needs internet and your consent) |
| **API Key** | A secret password that lets the app use your cloud AI account. Never share it or paste it into chats or reports |
| **Draft vs. Final Report** | A *Draft* is missing some scores or example answers. A *Final* report has all 10 scored and all 10 examples validated |
| **Loopback (127.0.0.1)** | A special address meaning "this computer only". Nothing outside can connect |
| **OS keyring / credential vault** | Your computer's built-in password safe (e.g. macOS Keychain) |
| **Run** | One complete practice interview, with its own saved report |

---

## License & Acknowledgments

PersonalInterviewSimulator is open-source software under the **MIT License** (see [LICENSE](LICENSE)).

Built with these excellent open-source projects:
- [Google ADK](https://github.com/google/adk-python): interview workflow and AI agent coordination
- [llama.cpp](https://github.com/ggml-org/llama.cpp): local AI text model server
- [whisper.cpp](https://github.com/ggml-org/whisper.cpp): local speech recognition
- [Qwen3.5](https://github.com/QwenLM): multilingual language models
- [FFmpeg](https://ffmpeg.org/): audio conversion
- [FastAPI](https://fastapi.tiangolo.com/): local web server
- [Ollama](https://ollama.com/): optional local/cloud model runner

---

<p align="center">Made with ❤️ for job seekers everywhere. Practise honestly, and good luck in your interview! 🎤</p>

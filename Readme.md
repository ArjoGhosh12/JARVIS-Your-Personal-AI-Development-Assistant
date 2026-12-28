
# 🤖 JARVIS — Personal AI Development Assistant

> Just A Rather Very Intelligent System

A Windows voice assistant inspired by Iron Man's J.A.R.V.I.S. for software development, desktop automation, research and everyday planning.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)
![Groq](https://img.shields.io/badge/Groq-LLM-orange)
![PySide6](https://img.shields.io/badge/PySide6-GUI-green)
![Windows](https://img.shields.io/badge/Windows-11-blue?logo=windows)
![SQLite](https://img.shields.io/badge/SQLite-Persistent_Memory-003B57?logo=sqlite)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Codebase_RAG-purple)
![Voice](https://img.shields.io/badge/Voice-Local_Recognition-0078D4)
![Phase](https://img.shields.io/badge/Phase-6.0_Engineering_Agent-8A2BE2)
![Status](https://img.shields.io/badge/Status-Active_Development-yellow)

---

## 📌 Overview

J.A.R.V.I.S. combines local speech recognition, a FastAPI backend and Groq for conversational responses. It can inspect software projects, manage development services, answer questions and organize tasks, reminders and daily briefings.

The Dynamic Island shows voice activity, notifications and engineering progress. Local dashboards provide access to memory, productivity and [engineering sessions](#engineering-dashboard).

> **Try it:** Say “Hey Jarvis,” wait for the listening indicator and ask “Explain Docker.” Say “Stop” during the reply, then ask “How is it different from Kubernetes?” within the follow-up window.

## ✨ Features

### 🎙️ Intelligent Voice Interaction

- One SoundDevice microphone stream shared by wake detection, recording and interruption detection.
- OpenWakeWord ONNX activation with a confidence threshold, consecutive detections and cooldown.
- Automatic ambient calibration, adaptive speech detection, pre-roll and bounded recording.
- Local Faster Whisper recognition using one CPU INT8 model and a bounded work queue.
- Vocabulary hints for names such as FloodWatch, VisionDrive, FastAPI, CUDA and PyTorch.
- Optional provisional previews from short windows. Only final transcripts reach command routing.
- Serialized speech playback for replies, reminders, daily briefings and proactive alerts.
- Online Microsoft Edge TTS with Windows offline fallback and adjustable speech rate.

### 💬 Conversational Memory

- Continue speaking without repeating the wake word. The default follow-up window is 20 seconds.
- Keep up to six recent ordinary question-and-answer pairs in RAM, with a 6,000-character context budget.
- Use short clarification answers, pronouns, corrections and comparisons across turns.
- Retain an interrupted explanation so that “Make it simpler” has a subject.
- Resolve local time directly from Windows and use short city follow-ups for time and weather.
- Clear the current discussion with “New topic,” “Start over” or “Forget this conversation.” Standby and timeout also clear it.

Voice context is separate from typed chat and saved SQLite memories. The backend can send recent ordinary exchanges to Groq for conversational follow-ups. Private replies, approval requests and tool results stay out of this voice history. A response using earlier voice turns has no action tools available.

### 🛑 Speech Interruption

Say **Stop** during playback without a wake word, click **Stop speaking** on the Island or use a configured global shortcut. All three paths cancel the active response through the same speech controller.

- The local Windows English recognizer checks short microphone windows against a phrase grammar.
- Playback IDs prevent a delayed button request from cancelling the next reply.
- The assistant transitions from `SPEAKING` to `INTERRUPTED` to `LISTENING` without a spoken acknowledgement by default.
- Stopping an announcement leaves it unacknowledged and eligible for the configured delivery retry policy.

### 🖥️ Desktop Automation

- Launch desktop applications.
- Open websites and browser searches.
- Control system volume and media playback.
- Inspect CPU, RAM and battery usage.
- Execute approved terminal commands.
- Save and retrieve personal notes.
- Read approved local files.
- Automate keyboard input.

### 🔵 Dynamic Island Interface

- Animated floating desktop widget.
- Always-on-top interface.
- Automatic expansion during interactions.
- Standby, listening, speech detected, transcribing, thinking, speaking, approval, execution, interruption, microphone and connection states.
- Listening waveform based on measured microphone RMS levels.
- Optional preview text, finalized transcripts and playback status.
- Asynchronous stop-speaking control and notification cards.
- Quick access to the HUD and productivity dashboard.
- Windows startup integration.

### 📊 Interactive HUD Dashboard

- Iron Man-inspired visual interface.
- Real-time system telemetry.
- CPU and memory monitoring.
- Battery and charging information.
- Conversation history.
- Activity and execution logs.
- Animated arc reactor.
- WebSocket-based live updates.
- Desktop window controls.

### 👨‍💻 Developer Mode

JARVIS includes a dedicated development intelligence engine designed to assist software developers with their local projects.

#### Project Intelligence

- Automatic development project discovery.
- Programming language and framework detection.
- Registered project management.
- VS Code workspace integration.
- Project directory inspection.
- Cached project discovery.

#### Supported Framework Detection

- React.js
- Next.js
- Node.js
- Express.js
- NestJS
- FastAPI
- Flask
- Django
- Streamlit
- PyTorch
- TensorFlow
- YOLO
- LangChain
- Docker
- CUDA
- Java
- C/C++

#### Development Service Management

- Discover development services.
- Start configured frontend and backend servers.
- Stop and restart managed services.
- Monitor running processes.
- Inspect service ports.
- Retrieve development logs.
- Monitor CPU and memory consumption.
- Open locally hosted applications.

#### Git Intelligence

- Inspect repository status.
- List local and remote branches.
- Retrieve commit history.
- Analyze staged changes.
- Analyze unstaged changes.
- Summarize repository information.

#### Environment Intelligence

- Detect Python virtual environments.
- Inspect dependency configuration files.
- Identify available Python interpreters.
- Inspect Node.js installations.
- Detect Git, Docker and CUDA installations.
- Analyze project environment configurations.

### 🧠 Codebase Intelligence

- Inspect software project architecture.
- Analyze directory structures.
- Search source code across projects.
- Extract Python classes and functions using AST.
- Inspect function parameters.
- Read specific source files with approval.
- Identify TODO and FIXME comments.
- Analyze development logs.
- Identify potential causes of software errors.

### 🔎 Semantic Codebase RAG

- Local source-code indexing with AST-aware and token-aware chunking.
- Sentence Transformers (`all-MiniLM-L6-v2`) embeddings on CPU.
- Persistent ChromaDB vector collections and incremental indexing.
- Semantic retrieval with keyword and symbol reranking.
- Source-grounded implementation explanations with file and line references.
- Approval before private source code is sent to Groq.

### 🧠 Persistent Long-Term Memory

- SQLite-backed storage across application restarts.
- Semantic, episodic, preference, procedural and project memory categories.
- Explicit natural-language storage and recall without requiring Groq.
- Structured preferences, importance scores and access tracking.
- Semantic retrieval using local embeddings.
- Duplicate and contradiction analysis, expiration and maintenance previews.
- Optional background maintenance scheduler.
- Optional contextual memory injection, disabled by default.
- Approval-gated memory updates and deletion.
- Stored session browsing and export where session data exists. Automatic long-term recording of voice conversations remains unimplemented.

Memory integration is undergoing end-to-end testing. The local memory dashboard supports search, preference and session browsing, statistics and JSON export. Conversation history is optional during export.

### 📅 Tasks and Reminders

- Create tasks with priorities, projects and natural-language deadlines.
- Review today's tasks, overdue work, upcoming deadlines and project statistics.
- Schedule one-time reminders and daily, weekly or monthly reminders.
- Recover missed reminders and retry failed deliveries.
- Receive Dynamic Island notifications and spoken announcements during standby.
- Snooze or acknowledge notifications.

### 📋 Productivity Dashboard and Daily Briefings

- Browse tasks, reminders, calendar views, analytics and briefing history.
- Create and edit tasks and reminders, review deadlines and manage notification delivery.
- Generate daily, quick, developer and agenda summaries on demand.
- Schedule a daily briefing with missed-briefing recovery and a once-per-day delivery policy.
- Combine tasks, reminders, system health, project status, weather and news in a bounded spoken summary.

### 💡 Proactive Intelligence

- Monitor sustained system load, disk usage, battery level, development services, Git state and upcoming deadlines.
- Review observations, events and recommendations in the Intelligence view.
- Limit repeated recommendations using confidence thresholds, cooldowns, hourly limits and quiet hours.
- Require approval for monitoring changes and recommendation decisions. Approving a recommendation requests a fresh check.
- Keep application usage tracking optional and disabled by default.

### 🌦️ Real-Time Information

- Current weather conditions.
- Temperature and apparent temperature.
- Humidity and wind speed.
- Weather forecasts.
- International time zones.
- Local clock queries without a network lookup and city time via geocoding and time-zone data.
- Open-Meteo API integration.

### 🌐 Internet Research

- Real-time internet search using DDGS.
- Multiple search-provider fallback.
- Live news and headline retrieval.
- LLM-based search-result summarization.
- Source-aware responses.
- Direct verbal answers without opening a browser.
- Fallback responses when LLM summarization fails.

> Internet search reliability is currently being improved.
> Tavily Search API integration is planned.

### Engineering agent

- Inspect registered projects, review a sample of Git changes and plan work locally.
- Preview unified diffs and approve edits, test runs and rollback separately.
- Review test output, recent managed-service errors and suggested checks.
- Return to saved sessions after restarting JARVIS. Interrupted actions require a fresh decision.

### 🔐 Security and Approval System

- Explicit approval for sensitive operations.
- Approval-gated shell command execution.
- Controlled local file access.
- Credential-file filtering.
- Managed development service execution.
- Approval expiration and cancellation.
- Localhost-only backend.
- Protection against untrusted instructions in tool results.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    Mic[Single microphone stream] --> Ring[Bounded audio ring]
    Ring --> Wake[OpenWakeWord ONNX]
    Wake --> Record[Adaptive VAD and recorder]
    Ring --> Record
    Record --> STT[Faster Whisper CPU INT8]
    STT -->|Final text| Voice[Voice session and local controls]
    STT -.->|Optional preview| Metrics[Protected voice telemetry]
    Voice -->|Command and eligible context| API[FastAPI backend]
    API --> Route{Command routing}
    Route --> Local[Local commands and live information]
    Route --> LLM[Groq reasoning]
    LLM --> Gate{Sensitive tool?}
    Gate -->|Yes| Approval[User approval]
    Approval -->|Approved| Tools[Desktop and developer tools]
    Gate -->|No| Tools
    Tools --> RAG[Codebase RAG and ChromaDB]
    Local --> Memory[SQLite memory and productivity]
    Memory -.->|Optional saved memory context| LLM
    Local --> Reply[Response]
    Tools --> Reply
    RAG --> Reply
    LLM --> Reply
    Reply --> Speech[Serialized speech controller]
    Voice -->|Local reply| Speech
    Schedulers[Reminders, briefings and proactive checks] --> Delivery[Notification delivery]
    Delivery -->|Standby announcements| Speech
    Delivery --> Island[Dynamic Island]
    Speech --> Online[Edge TTS and Pygame]
    Speech --> Offline[Windows System.Speech]
    Ring -->|During speech| Stop[Local stop phrase detector]
    Stop --> Cancel[Cancel current playback]
    Island -->|Stop button| Cancel
    Shortcut[Optional shortcut] --> Cancel
    Cancel --> Speech
    Cancel -->|Resume| Record
    Voice --> Metrics
    Speech --> Metrics
    Metrics --> Island
    API --> HUD[HUD and WebSocket updates]
    API --> Pages[Memory and productivity dashboards]
```

---

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.12 |
| Backend Framework | FastAPI |
| ASGI Server | Uvicorn |
| Large Language Model | OpenAI GPT-OSS 120B |
| LLM Inference | Groq API |
| Wake Word Detection | OpenWakeWord with ONNX Runtime |
| Speech Recognition | Faster Whisper small, CPU INT8 |
| Stop Phrase Recognition | Python.NET and Windows System.Speech, en-US |
| Speech Synthesis | Microsoft Edge TTS and Windows System.Speech |
| Capture and Playback | SoundDevice, NumPy and pygame-ce |
| Voice Conversation | Bounded in-memory turn history |
| Desktop GUI | PySide6 |
| Desktop Dashboard | PyWebView |
| Frontend | HTML, CSS, JavaScript |
| Real-Time Communication | HUD WebSocket and authenticated HTTP polling for voice telemetry |
| System Monitoring | psutil |
| Desktop Automation | PyAutoGUI |
| Internet Search | DDGS |
| Weather Information | Open-Meteo |
| Code Analysis | Python AST |
| Embeddings | Sentence Transformers / all-MiniLM-L6-v2 |
| Codebase Vector Store | ChromaDB |
| Persistent Storage | SQLite for memory, productivity and proactive events |
| Semantic Retrieval | Local embeddings and hybrid ranking |
| Version Control | Git |
| Configuration | JSON, Environment Variables |
| Operating System | Windows 11 |

---

## 📂 Project Structure

Representative structure of the current implementation:

```text
JARVIS/
│
├── jarvis.py
├── main.py
├── run_scheduler.py
├── launcher.py
├── dynamic_island.py
├── start_island.py
├── index.html
├── requirements.txt
├── .env
├── .gitignore
│
├── start_jarvis.bat
├── start_island.bat
├── launch_jarvis.vbs
├── launch_island.vbs
│
├── config/
│   ├── projects.json
│   ├── developer_settings.json
│   ├── engineering_settings.json
│   ├── project_services.json
│   ├── productivity_settings.json
│   ├── proactive_settings.json
│   ├── voice_settings.json
│   ├── rag_settings.json
│   └── memory_settings.json
│
├── core/
│   ├── assistant.py
│   ├── approval.py
│   ├── engineering/         # Planning, approvals, patches, tests and recovery
│   ├── hud_client.py
│   ├── project_manager.py
│   ├── tool_router.py
│   ├── live_information.py
│   ├── live_commands.py
│   ├── internet_search.py
│   ├── research_commands.py
│   │
│   ├── rag_reasoning.py
│   ├── proactive/
│   │   ├── proactive_scheduler.py
│   │   ├── system_monitor.py
│   │   ├── developer_monitor.py
│   │   ├── productivity_monitor.py
│   │   ├── context_manager.py
│   │   ├── event_engine.py
│   │   ├── recommendation_engine.py
│   │   ├── action_manager.py
│   │   ├── delivery.py
│   │   └── proactive_api.py
│   ├── productivity/
│   │   ├── database.py
│   │   ├── datetime_parser.py
│   │   ├── task_manager.py
│   │   ├── task_analytics.py
│   │   ├── reminder_manager.py
│   │   ├── recurrence_manager.py
│   │   ├── reminder_scheduler.py
│   │   ├── task_reminders.py
│   │   ├── notification_client.py
│   │   ├── notification_delivery.py
│   │   ├── briefing_generator.py
│   │   ├── briefing_scheduler.py
│   │   ├── briefing_commands.py
│   │   ├── briefing_history.py
│   │   ├── briefing_api.py
│   │   ├── dashboard_service.py
│   │   ├── dashboard_api.py
│   │   ├── productivity_commands.py
│   │   ├── productivity_tools.py
│   │   └── productivity_api.py
│   ├── memory/
│   │   ├── memory_api.py
│   │   ├── memory_auth.py
│   │   ├── memory_export.py
│   │   ├── database.py
│   │   ├── memory_manager.py
│   │   ├── memory_classifier.py
│   │   ├── preference_manager.py
│   │   ├── semantic_memory.py
│   │   ├── memory_retriever.py
│   │   ├── memory_consolidator.py
│   │   ├── memory_maintenance.py
│   │   ├── memory_scheduler.py
│   │   ├── memory_tools.py
│   │   ├── memory_commands.py
│   │   └── memory_context_builder.py
│   └── developer/
│       ├── discovery.py
│       ├── framework_detector.py
│       ├── service_detector.py
│       ├── server_manager.py
│       ├── process_monitor.py
│       ├── git_manager.py
│       ├── environment_manager.py
│       ├── developer_tools.py
│       ├── codebase_analyzer.py
│       ├── symbol_analyzer.py
│       ├── log_analyzer.py
│       ├── embedding_engine.py
│       ├── code_chunker.py
│       ├── token_chunker.py
│       ├── vector_store.py
│       ├── codebase_indexer.py
│       ├── semantic_search.py
│       └── rag_tools.py
│
├── voice/
│   ├── advanced/
│   │   ├── audio_stream.py
│   │   ├── audio_processor.py
│   │   ├── audio_telemetry.py
│   │   ├── microphone_calibrator.py
│   │   ├── voice_activity_detector.py
│   │   ├── wake_word_manager.py
│   │   ├── contextual_vocabulary.py
│   │   ├── streaming_transcriber.py
│   │   ├── conversation_manager.py
│   │   ├── dialogue.py
│   │   ├── speech_controller.py
│   │   ├── interruption_manager.py
│   │   ├── benchmark_stop.py
│   │   ├── voice_commands.py
│   │   ├── voice_diagnostics.py
│   │   └── voice_api.py
│   ├── wake_word.py
│   ├── audio_recorder.py
│   ├── speech_to_text.py
│   ├── text_to_speech.py
│   ├── text_normalizer.py
│   └── speech_formatter.py
│
├── desktop/
│   ├── process_manager.py
│   ├── session_lock.py
│   ├── productivity.py
│   ├── dynamic_island_widget.py
│   └── tray.py
│
├── hud/
│   └── state.py
│
├── static/memory/           # Memory dashboard
├── static/engineering/      # Engineering dashboard
├── static/productivity/     # Productivity and Intelligence views
├── assets/
├── logs/
├── storage/                 # Local SQLite data (ignored by Git)
├── vector_db/               # Local vector indexes (ignored by Git)
├── test_memory_integration.py
├── test_productivity_integration.py
├── test_productivity_dashboard.py
├── test_notification_delivery.py
├── test_daily_briefing.py
├── test_proactive_intelligence.py
├── test_advanced_voice.py
├── test_engineering_agent.py
├── test_voice_interruption.py
├── test_voice_dialogue.py
└── Readme.md
```

---

## ⚙️ Installation

### Prerequisites

- Windows 11
- Python 3.12
- Miniconda or Anaconda
- Git
- Visual Studio Code
- Microphone supporting mono 16 kHz input and speakers or a headset
- Internet connection for initial model downloads, Groq, Edge TTS and online information
- Groq API key for the conversational backend
- Windows English (United States) speech recognizer and Python.NET for wake-free speech cancellation

### Step 1 — Clone the Repository

Clone this repository using its GitHub URL and navigate to the project directory.

### Step 2 — Create the Python Environment

```powershell
conda create -n jarvis python=3.12 -y
conda activate jarvis
```

### Step 3 — Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

Check the Python.NET bridge and Windows speech components in the activated environment.

```powershell
python -c "import clr"
Add-Type -AssemblyName System.Speech
[System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() |
    Select-Object Id, Culture
```

If the Python import fails, run `python -m pip install pythonnet`. The stop detector needs an `en-US` recognizer. Installed speech synthesis voices alone do not provide recognition. The Island button remains available if the recognizer cannot load.

### Step 4 — Configure Environment Variables

Create a `.env` file in the project root.

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
```

Obtain a Groq API key from:

https://console.groq.com/keys

For a new installation, generate one local access key for the memory and productivity dashboards, notification clients and voice telemetry. Keep the existing key when upgrading.

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Save the result as `JARVIS_MEMORY_KEY` in `.env` before starting JARVIS. The key must contain at least 32 characters.

Never commit the `.env` file to GitHub.

### Step 5 — Download Wake Word Models

```powershell
python -c "from openwakeword.utils import download_models; download_models()"
```

The Faster Whisper speech recognition model may also download during its first initialization.

### Step 6 — Configure Development Projects

Update the following configuration files according to your local development environment:

- `config/projects.json`
- `config/developer_settings.json`
- `config/project_services.json`

Verify all project paths, service commands and working directories before enabling development services.

### Step 7 — Configure Memory and RAG

Review `config/rag_settings.json` and `config/memory_settings.json`.

Keep the following memory integration defaults unless you explicitly want external personalization or scheduled maintenance:

```json
{
  "integration": {
    "enabled": true,
    "local_memory_commands": true,
    "automatic_context_injection": false,
    "allow_external_memory_context": false,
    "max_context_characters": 2500,
    "max_recalled_memories": 5,
    "enable_scheduler": false
  }
}
```

Merge these properties into the existing configuration. They control persistent memory separately from the current voice discussion.

Initialize the database:

```powershell
python -c "from core.memory.database import memory_db; memory_db.initialize()"
```

Embedding models may download on first use. Index only projects you intend to make available for retrieval.

### Step 8 — Configure Tasks and Reminders

Review `config/productivity_settings.json` before scheduling reminders.

- The default time zone is `Asia/Kolkata` and the date order is day/month/year.
- Tasks and reminders are stored in `storage/jarvis_productivity.db`.
- The backend starts the reminder scheduler automatically and checks for due reminders every five seconds.
- Automatic task deadline reminders are disabled by default. Enable `tasks.automatic_deadline_reminders` for a 30-minute advance reminder.
- The dashboard refresh interval is five seconds. Notification delivery polls every two seconds, with up to three attempts and a 15-second retry delay.
- The daily briefing is enabled at 08:00 in `Asia/Kolkata`. Review `daily_briefing.weather_location`, news topics, startup recovery and the 150-word speech limit.

### Step 9 — Configure Proactive Intelligence

Review `config/proactive_settings.json`. The current configuration enables monitoring every 30 seconds and developer checks every 120 seconds. Events use `storage/jarvis_proactive.db` with 30-day retention.

| Setting | Current value |
|---|---|
| Recommendation confidence threshold | 0.75 |
| Recommendation cooldown | 15 minutes |
| Maximum recommendations per hour | 4 |
| Quiet hours | 23:00–07:00 |
| Application usage tracking | Disabled |
| Automatic action execution | Disabled |

### Step 10 — Configure Advanced Voice

Review `config/voice_settings.json` before starting the voice engine. The following values describe the current configuration.

| Area | Setting |
|---|---|
| Capture | Mono INT16 at 16 kHz, 80 ms blocks, 16-block ring |
| Calibration | 3 seconds at startup, 0.5 seconds of recording pre-roll |
| Wake word | Hey Jarvis, threshold 0.40, 2-second cooldown |
| Recording | 15 seconds to start, 2 seconds of silence to finish, 45-second limit |
| Balanced recognition | Whisper small, CPU INT8, 4 threads, beam size 5 |
| Eco recognition | Same model, 2 threads, beam size 1, previews disabled |
| Conversation | Continuous mode, 20-second follow-up window, 6 exchanges |
| Voice | `en-GB-RyanNeural`, rate +5%, pitch -8 Hz |
| Interruption | Enabled, no wake word, 0.84 minimum confidence, 750 ms cooldown |
| Stop phrase window | 1 second, minimum speech duration 200 ms |
| Telemetry | Up to 15 updates per second, reduced in standby |

List devices first. Select a valid input ID from the output or use the Windows default.

```powershell
python -m voice.advanced.voice_diagnostics
python -m voice.advanced.voice_diagnostics --device default
```

For a specific microphone, replace `3` with its input ID. An existing `JARVIS_MIC_DEVICE` environment variable overrides the saved selection.

```powershell
python -m voice.advanced.voice_diagnostics --device 3
```

Choose **one** recognition profile. Changes apply at the next voice startup.

```powershell
# Current default
python -m voice.advanced.voice_diagnostics --mode balanced --no-preview

# Optional incremental previews
python -m voice.advanced.voice_diagnostics --mode balanced --preview

# Lower CPU use
python -m voice.advanced.voice_diagnostics --mode eco
```

The global stop shortcut is disabled initially. To enable it, choose an unused combination such as `Ctrl + Alt + X`.

```powershell
python -m voice.advanced.voice_diagnostics --stop-hotkey ctrl+alt+x
```

Use `python -m voice.advanced.voice_diagnostics --stop-hotkey off` to disable it. Keep the approval shortcuts free.

### Step 11 — Configure engineering

Check the project names, aliases and absolute paths in `config/projects.json`. The registry key doubles as the display name when `name` is omitted. Use distinct aliases. Install Git for Windows and make sure `git --version` works in the same environment as JARVIS.

Review `config/engineering_settings.json`. The defaults allow one active operation, ten iterations per session, up to ten files per patch and 500 added or removed lines. Existing files must be clean and tracked in a Git worktree. Use UTF-8 source files and existing parent directories.

External engineering generation is disabled by default. Local analysis and manual patches work without sending the project to Groq. To opt in, set `code_generation.allow_external_model` to `true` before starting JARVIS. Review the exact objective, filenames and source contents before authorizing disclosure. Secret filters can miss sensitive values. Applying a generated patch requires another approval.

---

## 🚀 Running JARVIS

### Dynamic Island Mode

```powershell
conda activate jarvis
.\start_island.bat
```

The launcher expects `%USERPROFILE%\miniconda3\envs\jarvis\python.exe`. It starts the backend, voice engine and Island together. Leave the microphone quiet during calibration, then wait for standby. A Windows session lock guards against duplicate voice processes.

### Full Dashboard Mode

```powershell
.\start_jarvis.bat
```

### Manual Backend Mode

```powershell
python -u jarvis.py
```

### Manual Voice Engine

With the backend already running:

```powershell
python -u main.py
```

### Dashboard URL

```text
http://127.0.0.1:8765
```

### Memory Dashboard

Open [Memory Dashboard](http://127.0.0.1:8765/memory) on the same computer and enter your `JARVIS_MEMORY_KEY`.

### Productivity Dashboard

Open [Productivity](http://127.0.0.1:8765/productivity) or [Intelligence](http://127.0.0.1:8765/productivity#intelligence) locally. Use the same `JARVIS_MEMORY_KEY` for protected data. The HUD, desktop tray and Island also provide productivity shortcuts.

### Engineering dashboard

Open [Engineering](http://127.0.0.1:8765/engineering) or choose **Open Engineering Dashboard** from the Dynamic Island menu. Enter your `JARVIS_MEMORY_KEY` on the local page.

1. Select a registered project and describe the expected behaviour. Leave **Editable paths** empty for inspection only. For an edit, enter project-relative paths such as `src/app.py`, one per line, with forward slashes.
2. Choose **Analyze & plan**. Review the sampled evidence, affected files, risks and test strategy. **Resume analysis** refreshes the sample before editing.
3. For a local edit, open **Prepare a local patch**. The example below works only if `src/app.py` is in scope and contains exactly one matching line of text.

   ```json
   {
     "changes": [
       {"path": "src/app.py", "before": "MAX_ITEMS = 10", "after": "MAX_ITEMS = 20"}
     ]
   }
   ```

4. Choose **Preview patch** and read the diff. Select **Request voice or keyboard approval** to start the [approval prompt](#-approval-mechanism). A proposal expires after five minutes. A changed target requires a new review.
5. Use **Prepare test run** when a supported command is detected. Check the executable, arguments and working directory. Approved tests run in the backend Python environment with your Windows permissions. They can modify files and access the network.
6. Use **Prepare rollback** to review restoration of applied files. Rollback can remove unchanged files created by that operation. If a file has been replaced, edited or staged, resolve the conflict manually.

For JARVIS itself, the runner uses the explicit regression modules listed under Testing. Some other `test_*.py` files are live demos. For other projects, the agent checks sampled test imports and configuration before proposing a runner. If pytest is unavailable, only detected unittest cases are eligible. No packages are installed automatically. Choose **Resume analysis** to refresh an old test plan before requesting approval again.

**Completed** describes the last operation. Check **Test results** for the current version and **Test history** for earlier runs. A new analysis, edit or rollback clears the current verdict. On restart, check the progress and checkpoint history of any interrupted operation before proceeding. Multi-file edits are atomic per file.

Sessions, diffs, reports and original file contents are stored locally in the `engineering_sessions` table of `storage/jarvis_engineering.db`. This SQLite file is unencrypted. Protect it as you would the source repository.

### Interactive API Documentation

```text
http://127.0.0.1:8765/docs
```

Choose one launch mode. For manual operation, start the backend and voice engine in separate activated terminals. Close the existing supervisor before switching modes.

---

## 🎤 Example Voice Commands

Activate the assistant by saying:

> Hey Jarvis

Wait for the listening indicator before the first command. During continuous conversation, speak again within the follow-up window.

### Conversation and Clarification

| First request | Follow-up |
|---|---|
| Explain machine learning. | Give me a practical example. |
| Compare Python and Java. | Which one is easier to learn? |
| Explain Docker. | Stop. Then ask “How is it different from Kubernetes?” |
| What time is it? | London? Then ask “And in Tokyo?” |
| What is the weather in Delhi? | What about Mumbai? |

If JARVIS asks which city you mean, answer with the city name. Use “Repeat that” to replay a recent reply. For an operation such as deleting a file, specify the target explicitly.

### Speech Interruption

During speech, say any phrase configured in `barge_in.stop_phrases`.

| Short commands | Longer commands |
|---|---|
| Stop | Jarvis stop |
| Wait | Stop speaking |
| Hold on | That's enough |
| Be quiet | Cancel speech |

If playback contains the same phrase, try another phrase or use the Island button. Stopping speech does not undo a completed operation.

### Voice Settings and Diagnostics

- Calibrate my microphone.
- Check my microphone.
- Show voice diagnostics.
- Speak slower.
- Speak faster.
- Enable continuous conversation.
- Disable continuous conversation.
- Enable interruption mode.
- Disable interruption mode.

### Desktop Automation

- Open Visual Studio Code.
- Open Chrome.
- Increase the volume.
- Open File Explorer.
- What is my CPU usage?
- How much RAM is available?

### Developer Intelligence

- Give me all my development projects.
- Open FloodWatch in VS Code.
- What frameworks does VisionDrive use?
- Check the Git status of JARVIS.
- Show the latest Git commits.
- Inspect the Python environment of JARVIS.
- Show all running development services.
- Inspect the project structure of JARVIS.
- Find the speak function in JARVIS.
- Search the source code for Groq.
- Find all TODO comments.

### Engineering

- Analyze my FloodWatch project.
- Create an implementation plan for FloodWatch.
- Inspect the backend architecture.
- Review my uncommitted changes.
- Find the cause of this development error.
- Show my engineering tasks.
- Show the proposed changes.
- Show the test results.
- Cancel the current engineering task.
- Show my engineering history.
- Open my engineering dashboard.

For project follow-ups, JARVIS uses the most recently updated engineering session for five minutes. If several projects are registered and the reference is unclear, name the project first. **Stop speaking** interrupts playback. Use **Cancel the current engineering task** to request cancellation of engineering work.

### Real-Time Information

- What is the temperature in Kolkata?
- What is the current time in Tokyo?
- What is the weather in London?
- Give me the weather forecast for Bhubaneswar.

### Internet Research

- Search the internet for the latest Python release.
- Tell me the latest news about India.
- Compare PyTorch and TensorFlow.
- Research recent developments in artificial intelligence.
- Find the latest information about ISRO.

### Semantic Codebase RAG

- Index my FloodWatch project.
- Show my indexed projects.
- Check the index status of FloodWatch.
- Perform a semantic code search for collision detection in VisionDrive.
- Explain how flood prediction is implemented in FloodWatch.

Index a project before requesting semantic explanations. Use exact discovered project names if aliases are not resolved.

### Persistent Memory

- Remember that I prefer VS Code for Python development.
- Which IDE do I normally use?
- Remember that FloodWatch is my primary project.
- What is my primary project?
- Recall FloodWatch.
- Show my preferences.
- Memory statistics.
- Check your memory health.
- Check memory scheduler.
- Forget my stored FloodWatch memory (requires approval and a verified memory ID).

### Tasks and Reminders

- Add a high priority task to review the API by tomorrow at 5 PM
- Show my tasks for today
- Show my overdue tasks
- Remind me to check the build in 20 minutes
- Remind me every Monday at 9 AM to review the sprint
- Show my reminders

### Productivity and Daily Briefings

- Open my productivity dashboard.
- Show my productivity analytics.
- Open the reminder center.
- Give me a quick briefing.
- Read my developer briefing.
- What is my agenda today?
- Read my last briefing.
- Set my daily briefing time to 8 AM.
- Enable daily briefing.
- Disable daily briefing.

### Proactive Intelligence

- What needs my attention?
- Check my system health.
- Show proactive recommendations.
- Are there any development problems?
- What should I work on next?
- Show my recent alerts.
- Dismiss this recommendation.
- Enable proactive monitoring.
- Disable proactive monitoring.

### Assistant Controls

- Repeat that.
- New topic.
- Forget this conversation.
- Cancel conversation.
- Go to sleep.
- Go to standby.
- Stop listening.
- Shutdown Jarvis.

---

## 🔌 REST API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Interactive HUD dashboard |
| GET | `/health` | Backend health and tool registration |
| POST | `/chat` | Process natural language commands |
| POST | `/confirm` | Approve a pending operation |
| POST | `/reject` | Reject a pending operation |
| GET | `/hud/state` | Retrieve current HUD state |
| POST | `/hud/update` | Update assistant state |
| GET | `/developer/status` | Development service status |
| GET | `/memory` | Local memory dashboard |
| GET | `/productivity` | Productivity dashboard and Intelligence view |
| GET | `/memory/status` | Memory statistics, scheduler and external-context status |
| WebSocket | `/ws` | Real-time HUD communication |

### Protected Local APIs

Requests to `/memory/status`, `/api/memory/*`, `/api/productivity/*`, `/api/engineering/*` and `/api/voice/*` require a loopback connection and the `X-Memory-Key` header.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/memory/memories`, `/api/memory/search` | Browse and search memories |
| GET | `/api/memory/preferences`, `/api/memory/sessions` | Review preferences and stored sessions |
| GET | `/api/memory/sessions/{session_id}` | Inspect a session |
| GET | `/api/memory/settings`, `/api/memory/statistics` | Inspect configuration and usage |
| GET | `/api/memory/export` | Export memory as JSON |
| GET | `/api/productivity/status` | Check the reminder scheduler |
| GET | `/api/productivity/reminders`, `/api/productivity/reminders/recurring` | Review reminders |
| GET | `/api/productivity/tasks` | List tasks or append `/today`, `/overdue` or `/upcoming` |
| GET | `/api/productivity/analytics` | View statistics or append `/projects` or `/report` |
| GET | `/api/productivity/notifications`, `/api/productivity/notifications/active` | Review notifications |
| POST | `/api/productivity/notifications/{notification_id}/snooze` | Defer a notification |
| POST | `/api/productivity/notifications/{notification_id}/acknowledge` | Acknowledge a notification |

#### Dashboard, Briefing and Intelligence APIs

The following paths are relative to `/api/productivity`.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/dashboard/overview`, `/dashboard/calendar`, `/dashboard/analytics` | Review work, calendar entries and trends |
| GET | `/dashboard/records/{kind}` | Browse records by category |
| GET, PUT | `/dashboard/settings` | Read or update dashboard preferences |
| POST | `/dashboard/tasks`, `/dashboard/reminders` | Create a task or reminder |
| PUT | `/dashboard/tasks/{item}`, `/dashboard/reminders/{item}` | Edit an item |
| POST | `/dashboard/tasks/{item}/{action}`, `/dashboard/reminders/{item}/cancel` | Change task state or cancel a reminder |
| GET | `/briefings/status`, `/briefings/latest`, `/briefings/history` | Inspect scheduling and saved briefings |
| POST | `/briefings/generate` | Generate a briefing |
| GET, PATCH | `/briefings/settings` | Read or change briefing settings |
| GET | `/proactive`, `/proactive/status`, `/proactive/observations` | Review the monitor and current observations |
| GET | `/proactive/events`, `/proactive/recommendations`, `/proactive/recommendations/{nid}` | Inspect events and recommendations |
| POST | `/proactive/recommendations/{nid}/{action}` | Request approval for a recheck, rejection, dismissal or snooze |
| GET, POST | `/proactive/config` | Read configuration or request an approved change |
| GET, DELETE | `/proactive/usage` | Inspect usage data or request approved removal |
| GET | `/notifications/{notification_id}/status` | Inspect delivery status |
| POST | `/notifications/claim`, `/notifications/{notification_id}/delivery/{outcome}` | Internal delivery claims and receipts |

#### Engineering APIs

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/engineering/sessions` | Recent sessions, registered projects and model availability |
| GET | `/api/engineering/sessions/{id}` | Plan, events, diffs, findings, reports and checkpoint metadata |
| GET | `/api/engineering/progress` | Brief status for the Dynamic Island |
| POST | `/api/engineering/actions` | Submit an action or request cancellation |

Actions are `create`, `analyze`, `patch`, `generate`, `test`, `rollback`, `approve` and `cancel`. The `approve` action starts an interactive decision for a specific proposal. A successful HTTP submission returns the session ID. Read the session for the outcome.

#### Voice APIs

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/voice/diagnostics` | Latest device, RMS, peak, clipping, speech activity, wake score, recording duration, inference latency, CPU, memory and playback state |
| POST | `/api/voice/snapshot` | Internal telemetry update from the voice engine |
| POST | `/api/voice/engineering-decision` | Internal response to a single active engineering prompt |
| POST | `/api/voice/stop/{token}` | Request cancellation for the current playback ID |

The latest snapshot expires after three seconds without updates. It can include preview and final text, a reply excerpt and a short RMS history. A stale stop token returns HTTP 409. The voice client receives cancellation through its telemetry exchange.

Voice requests use `X-Jarvis-Voice: 1` on `/chat` and may supply `voice_context` pairs with `question`, `answer` and `interrupted` fields. This header selects conversation handling and grants no additional permissions.

### Example API Request

```powershell
$body = @{
    text = "What is the temperature in Kolkata?"
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8765/chat" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

---

## 🔒 Approval Mechanism

Sensitive operations require explicit user approval before execution.

Examples include:

- Executing terminal commands.
- Reading selected local files.
- Inspecting private source code.
- Starting or stopping development services.
- Retrieving selected repository information.

For voice tool requests and engineering approvals, wait for **Respond now**. Say exactly **approved** to proceed or **not approved** to reject. One unclear response leaves the keyboard shortcuts available until the 30-second window closes. Silence never approves an operation.

Engineering voice responses require the voice engine in standby and telemetry enabled in `config/voice_settings.json`. Use the keyboard if the microphone is busy or unavailable. Proactive intelligence changes still use keyboard approval.

| Shortcut | Action |
|---|---|
| Ctrl + Shift + Y | Approve operation |
| Ctrl + Shift + N | Reject operation |
| Ctrl + Alt + J | Toggle Dynamic Island |
| Ctrl + Alt + X | Stop speech if configured with the example shortcut |

Interrupting an ordinary voice confirmation requests rejection. An interrupted engineering prompt leaves its keyboard window open. Speech recognition cannot verify who is speaking. Keep background audio quiet and use the rejection shortcut if you hear an unexpected prompt.

---

## 🧪 Testing

Validate Python source files:

```powershell
python -m py_compile jarvis.py main.py core/tool_router.py
python -m compileall -q voice core/developer core/productivity core/proactive desktop
```

Check tool registration and routing, then run the live command suite with the backend running.

```powershell
python -u test_backend.py
python -u test_router.py
python -u test_jarvis.py
```

Test individual modules:

```powershell
python test_jarvis.py Internet
python test_jarvis.py News
python test_jarvis.py Weather
python test_jarvis.py Git
python test_jarvis.py Codebase
python test_jarvis.py Projects
```

### Engineering, Voice, Memory, Productivity and Proactive Regression Tests

Run from the project root with the Conda environment activated. These tests use synthetic audio and mocked services for voice interactions.

```powershell
python -B -m unittest `
    test_advanced_voice test_voice_interruption test_voice_dialogue `
    test_notification_delivery test_daily_briefing test_productivity_dashboard `
    test_productivity test_productivity_integration test_task_manager `
    test_reminder_scheduler test_datetime_parser test_proactive_intelligence `
    test_memory_api test_engineering_agent
```

Run `python -B -m unittest test_engineering_agent -v` for the focused engineering suite. It uses temporary Git repositories and databases, mocked model responses and simulated approval inputs. It also exercises Windows junction protection, subprocess timeout and cancellation. Check microphone recognition and physical hotkeys separately on the desktop.

### Synthetic Stop Latency

```powershell
python -B -m voice.advanced.benchmark_stop
```

This Windows benchmark feeds synthesized “stop” audio to the local recognizer at eight block alignments. It measures speech onset to a mocked mixer stop call. It uses neither a physical microphone nor audible playback.

| Reference measurement | Result |
|---|---|
| Successful detections | 8 of 8 |
| Median | 467.75 ms |
| Range | 434.3–523.2 ms |
| Below 500 ms | 6 of 8 |

### Manual Voice Checks

1. Start the Island and wait for calibration to finish. Check microphone diagnostics and the listening waveform.
2. Ask for a long explanation. Say “Stop” during playback and immediately ask a related question without the wake word.
3. Repeat with the Island button and optional shortcut. Confirm that the next response plays normally.
4. Try both speakers and a headset. Check whether JARVIS hearing its own speech triggers an interruption.
5. Interrupt a test announcement and verify it remains unacknowledged. Confirm that an unrelated reminder still arrives.
6. Say “New topic” or wait for standby. Check that a new question does not inherit the previous discussion.

Monitor application logs:

```powershell
Get-Content .\logs\island.log -Encoding UTF8 -Tail 50 -Wait
```

---

## 🧪 Memory and RAG Validation

Run from the project root in the `jarvis` Conda environment:

```powershell
python -m py_compile jarvis.py core/tool_router.py
python -m compileall -q core/memory core/developer
python -m unittest test_memory_api
python -u test_memory_integration.py
```

Expected integration-test result: `ALL 11 MEMORY INTEGRATION TESTS PASSED`.

With the backend running:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
$key = Read-Host "JARVIS_MEMORY_KEY" -AsSecureString
$headers = @{ "X-Memory-Key" = [System.Net.NetworkCredential]::new("", $key).Password }
Invoke-RestMethod http://127.0.0.1:8765/memory/status -Headers $headers | ConvertTo-Json -Depth 10
Invoke-RestMethod http://127.0.0.1:8765/api/productivity/status -Headers $headers
Invoke-RestMethod http://127.0.0.1:8765/api/productivity/briefings/status -Headers $headers
Invoke-RestMethod http://127.0.0.1:8765/api/productivity/proactive/status -Headers $headers
Invoke-RestMethod http://127.0.0.1:8765/api/voice/diagnostics -Headers $headers |
    Select-Object state, device, rms, peak, clipping, latency_ms, cpu, rss_mb, playback
Remove-Variable headers, key
```

Check the registered tool count through `/health` and verify scheduler status before testing a timed reminder.

Verify explicit storage and recall, restart JARVIS and repeat recall, then verify that rejecting a deletion request leaves the memory intact. Test RAG indexing and source-grounded retrieval separately. Syntax and mocked tests do not establish voice or live API functionality.

---

## 📈 Development Roadmap

### Version 1 — Core Voice Assistant

- Wake-word detection
- Speech recognition
- Speech synthesis
- LLM integration
- Desktop automation

### Version 2 — Desktop Experience

- Interactive HUD dashboard
- Dynamic Island
- System telemetry
- Windows startup integration
- Background process management

### Version 3 — Developer Intelligence

- Project discovery
- Framework detection
- Development service management
- Git intelligence
- Environment inspection

### Version 4 — Advanced Intelligence

- Real-time weather information
- International time information
- Speech formatting
- Internet research implementation
- Live news implementation
- Codebase analysis implementation
- Python AST analysis
- Development log analysis
- Internet search reliability improvements
- Tavily Search API integration (planned)
- Semantic codebase search
- Codebase RAG
- Vector-based project knowledge

### Version 5 — Persistent Memory and Productivity

- SQLite-based long-term memory (integration testing)
- Explicit storage, semantic recall and structured preferences (integration testing)
- Memory consolidation and optional maintenance scheduler (integration testing)
- Optional contextual memory injection (disabled by default)
- Full conversation persistence and historical recall (pending integration)
- Local memory dashboard, access key protection and JSON export
- Task management, analytics, recurring reminders and background scheduling
- Dynamic Island and voice notifications with snooze and acknowledgement
- Productivity dashboard with calendar views, analytics and desktop shortcuts
- Scheduled daily briefings, history, missed-briefing recovery and on-demand summaries
- Proactive system, development and productivity monitoring with approval-gated decisions
- External calendar synchronization (planned)

#### Phase 5.3 — Advanced Voice Intelligence

- Shared microphone capture, automatic calibration, adaptive VAD and device recovery
- CPU INT8 transcription, technical vocabulary hints and optional incremental previews
- Centralized speech playback, Windows fallback and wake-free interruption
- Protected diagnostics, measured listening waveform and Island playback controls
- Short-term conversational memory, clarification handling and follow-ups after interruption
- Physical microphone, speaker feedback and audible latency validation (pending)

### Version 6 — Engineering Agent

Phase 6.0 includes local planning, optional Groq patch proposals, approval-controlled file edits, Python test execution, diagnostic suggestions and conflict-aware rollback. Git inspection is read-only. Dependency management, Git mutations and experiment automation remain future work.

### Version 7 — Multi-Agent Architecture

- Research Agent
- Coding Agent
- System Monitoring Agent
- Productivity Agent
- Planning Agent
- Agent orchestration
- MCP integration
- Autonomous task execution

---

## ⚠️ Current Limitations

- Internet retrieval depends on external search providers.
- DDGS search providers may return empty results.
- Groq API rate limits can affect response times.
- Microphone quality, fan noise and speaker bleed affect speech detection. A headset can improve reliability.
- Playback-aware filtering suppresses matching phrases found in the response. It does not perform acoustic echo cancellation and can suppress a genuine request.
- The stop detector requires an English Windows recognizer and a brief pause. The synthetic benchmark does not guarantee a sub-500 ms response on hardware.
- Whisper previews use bounded windows and may be incomplete. High CPU use or slow inference can suppress previews.
- General follow-ups depend on model interpretation. Requests involving a tool or a private response can clear the discussion context.
- Some developer tools require explicit approval.
- Codebase analysis uses bounded source-file scanning.
- Tool routing and codebase integration are undergoing regression testing.
- Keep the backend running for scheduled reminders and briefings. Missed items can be recovered on restart.
- Automatic conversation recording and historical-session recall are not fully integrated.
- Semantic indexes may become stale after source-code changes.
- Local embeddings and speech models can increase RAM usage.
- Engineering inspection samples up to 32 source files and compares up to six against Git. Semantic matching requires the existing local embedding model and index to be loaded.
- The engineering runner supports pytest and unittest. Its process controls do not provide a security sandbox. Review findings and debugging hypotheses need human verification.
- Groq, Edge TTS and live information services require connectivity. Windows speech synthesis provides offline playback when available.

---

## 🔏 Privacy and Security

JARVIS is designed primarily for personal desktop use.

- API credentials must be stored securely in `.env`.
- Sensitive files should never be committed to GitHub. Exclude `.env`, `storage/`, `vector_db/`, `logs/` and local environments from version control.
- Local operations are subject to approval requirements.
- Wake detection, microphone transcription and stop recognition run locally. The voice pipeline does not send microphone audio to Groq or save raw recordings by default.
- Finalized requests, eligible recent conversation and approved source-code or tool results may be transmitted to Groq. Voice context expires with the session and is separate from optional saved-memory injection.
- Edge TTS sends spoken response text to an external online service. This can include notification content. Replies explicitly marked private use Windows speech synthesis.
- Voice diagnostics can contain sensitive text. Keep the local access key private and avoid sharing unredacted snapshots.
- Proactive monitoring can inspect the foreground application and project. Screenshot capture, keystroke capture, window-title storage and usage tracking are disabled in the current configuration.
- Explicit local memory commands and approved memory results are designed to remain outside Groq conversation history.
- Automatic memory context transmission requires both external-context settings to be enabled.
- SQLite databases and vector indexes are local but are not encrypted by default.
- Memory deletion does not guarantee removal from backups, logs or other copies.
- The general chat, HUD and approval interfaces do not share the protected APIs’ key requirement. Keep the backend on loopback and restrict access to the Windows account.
- Internet queries are transmitted to external search providers.
- Credential filtering is best-effort and does not guarantee complete secret detection.
- The local backend should not be exposed publicly without authentication and additional security controls.

---

## 🎯 Project Vision

J.A.R.V.I.S. brings voice interaction, project knowledge, persistent memory and daily planning into one desktop assistant. The goal is to make it easier to move between a technical discussion, a development task and a reminder without losing the thread of the conversation.

Future work includes more reliable acoustic interruption, external calendar integration and broader test framework support.

---

## 👨‍💻 Author

### Arjo Ghosh

Software Developer | AI/ML Enthusiast | Full-Stack Developer

---

## 🙏 Acknowledgements

- OpenAI
- Groq
- FastAPI
- OpenWakeWord
- Faster Whisper
- Microsoft Edge TTS and Windows System.Speech
- Python.NET, SoundDevice and pygame-ce
- Open-Meteo
- PySide6
- Sentence Transformers
- ChromaDB
- SQLite
- The open-source developer community

Inspired by the fictional J.A.R.V.I.S. assistant from the Iron Man franchise. This is an independent personal software project.

---

<p align="center">
    <b>JARVIS</b><br>
    Engineering Intelligence Beyond Conventional Assistants.<br><br>
    <i>"All systems operational, sir."</i>
</p>


# 🤖 JARVIS — Personal AI Development Assistant

> Just A Rather Very Intelligent System

An intelligent, voice-controlled desktop assistant inspired by Iron Man's J.A.R.V.I.S., designed for software developers, desktop automation, real-time information retrieval and everyday productivity.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)
![Groq](https://img.shields.io/badge/Groq-LLM-orange)
![PySide6](https://img.shields.io/badge/PySide6-GUI-green)
![Windows](https://img.shields.io/badge/Windows-11-blue?logo=windows)
![SQLite](https://img.shields.io/badge/SQLite-Persistent_Memory-003B57?logo=sqlite)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Codebase_RAG-purple)
![Status](https://img.shields.io/badge/Status-Active_Development-yellow)

---

## 📌 Overview

J.A.R.V.I.S. is a Python-based personal AI assistant that combines Large Language Models, natural language processing, speech recognition, desktop automation and software development intelligence.

Unlike conventional chatbots, JARVIS is designed to interact directly with the operating system, understand local development projects, inspect source code, manage development services and retrieve real-time information.

The system features an Iron Man-inspired interactive HUD dashboard and an animated Dynamic Island interface, providing a seamless desktop assistant experience.

## ✨ Features

### 🎙️ Intelligent Voice Interaction

- Hands-free activation using "Hey Jarvis".
- Wake-word detection using OpenWakeWord.
- Speech recognition using Faster Whisper.
- Natural voice responses using Microsoft Edge TTS.
- Context-aware conversational interactions.
- Technical terminology and pronunciation normalization.
- Automatic standby and wake-up functionality.
- Time-based personalized greetings.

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
- Real-time assistant status.
- Animated audio visualization.
- User command and assistant response display.
- Quick access to the full dashboard.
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
- Conversation/session storage infrastructure; automatic recording and historical-session recall are not yet fully integrated.

Memory integration is undergoing end-to-end testing. The local memory dashboard supports search, preference and session browsing, statistics and JSON export. Conversation history is optional during export.

### 📅 Tasks and Reminders

- Create tasks with priorities, projects and natural-language deadlines.
- Review today's tasks, overdue work, upcoming deadlines and project statistics.
- Schedule one-time reminders and daily, weekly or monthly reminders.
- Recover missed reminders and retry failed deliveries.
- Receive Dynamic Island notifications and spoken announcements during standby.
- Snooze or acknowledge notifications.

### 🌦️ Real-Time Information

- Current weather conditions.
- Temperature and apparent temperature.
- Humidity and wind speed.
- Weather forecasts.
- International time zones.
- Current local time in different cities.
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
    A[User voice] --> B[OpenWakeWord]
    B --> C[Audio recorder]
    C --> D[Faster Whisper]
    D --> E[Text normalization]
    E --> F[FastAPI backend]
    F --> G{Command routing}
    G --> H[Local commands]
    G --> I[Groq reasoning and tool router]
    H --> M[SQLite memory and local retrieval]
    H --> L[Live information and research]
    I --> J{Approval required?}
    J -->|Yes| K[User confirmation]
    J -->|No| Q[Tool execution]
    K -->|Approved| Q
    K -->|Rejected| S[Response]
    Q --> N[Desktop and developer tools]
    Q --> R[Codebase RAG]
    Q --> M
    R --> V[ChromaDB and MiniLM]
    V --> S
    N --> S
    M --> S
    L --> S
    I --> S
    M -. Optional external context .-> I
    S --> T[Speech formatter]
    T --> U[Edge TTS]
    F --> W[HUD state manager]
    W --> X[Dynamic Island]
    W --> Y[Interactive dashboard]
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
| Wake Word Detection | OpenWakeWord |
| Speech Recognition | Faster Whisper |
| Speech Synthesis | Microsoft Edge TTS |
| Audio Processing | SoundDevice, NumPy |
| Desktop GUI | PySide6 |
| Desktop Dashboard | PyWebView |
| Frontend | HTML, CSS, JavaScript |
| Real-Time Communication | WebSockets |
| System Monitoring | psutil |
| Desktop Automation | PyAutoGUI |
| Internet Search | DDGS |
| Weather Information | Open-Meteo |
| Code Analysis | Python AST |
| Embeddings | Sentence Transformers / all-MiniLM-L6-v2 |
| Codebase Vector Store | ChromaDB |
| Persistent Memory | SQLite |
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
│   ├── project_services.json
│   ├── productivity_settings.json
│   ├── rag_settings.json
│   └── memory_settings.json
│
├── core/
│   ├── assistant.py
│   ├── approval.py
│   ├── hud_client.py
│   ├── project_manager.py
│   ├── tool_router.py
│   ├── live_information.py
│   ├── live_commands.py
│   ├── internet_search.py
│   ├── research_commands.py
│   │
│   ├── rag_reasoning.py
│   ├── productivity/
│   │   ├── database.py
│   │   ├── datetime_parser.py
│   │   ├── task_manager.py
│   │   ├── task_analytics.py
│   │   ├── reminder_manager.py
│   │   ├── recurrence_manager.py
│   │   ├── reminder_scheduler.py
│   │   ├── notification_delivery.py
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
│   ├── wake_word.py
│   ├── audio_recorder.py
│   ├── speech_to_text.py
│   ├── text_to_speech.py
│   ├── text_normalizer.py
│   └── speech_formatter.py
│
├── desktop/
│   ├── process_manager.py
│   ├── dynamic_island_widget.py
│   └── tray.py
│
├── hud/
│   └── state.py
│
├── static/memory/           # Memory dashboard
├── assets/
├── logs/
├── storage/                 # Local SQLite data (ignored by Git)
├── vector_db/               # Local vector indexes (ignored by Git)
├── test_memory_integration.py
├── test_productivity_integration.py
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
- Working microphone and speakers
- Internet connection
- Groq API key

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

### Step 4 — Configure Environment Variables

Create a `.env` file in the project root.

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
```

Obtain a Groq API key from:

https://console.groq.com/keys

Generate a local access key for the memory dashboard and protected APIs.

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Save the result as `JARVIS_MEMORY_KEY` in `.env` before starting JARVIS. The key must contain at least 32 characters.

Never commit the `.env` file to GitHub.

### Step 5 — Download Wake Word Models

```powershell
python -c "import openwakeword; openwakeword.utils.download_models()"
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

Merge these properties into the existing configuration rather than replacing the entire file.

Initialize the database:

```powershell
python -c "from core.memory.database import memory_db; memory_db.initialize()"
```

Embedding models may download on first use. Index only projects you intend to make available for retrieval.

---

### Step 8 — Configure Tasks and Reminders

Review `config/productivity_settings.json` before scheduling reminders.

- The default time zone is `Asia/Kolkata` and the date order is day/month/year.
- Tasks and reminders are stored in `storage/jarvis_productivity.db`.
- The backend starts the reminder scheduler automatically and checks for due reminders every five seconds.
- Automatic task deadline reminders are disabled by default. Enable `tasks.automatic_deadline_reminders` for a 30-minute advance reminder.

---

## 🚀 Running JARVIS

### Dynamic Island Mode

```powershell
conda activate jarvis
.\start_island.bat
```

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

### Interactive API Documentation

```text
http://127.0.0.1:8765/docs
```

Avoid launching multiple service supervisors simultaneously.

---

## 🎤 Example Voice Commands

Activate the assistant by saying:

> Hey Jarvis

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

### Assistant Controls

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
| GET | `/memory/status` | Memory statistics, scheduler and external-context status |
| WebSocket | `/ws` | Real-time HUD communication |

### Protected Local APIs

Requests to `/memory/status`, `/api/memory/*` and `/api/productivity/*` require a loopback connection and the `X-Memory-Key` header.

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

Keyboard shortcuts in the voice approval interface:

| Shortcut | Action |
|---|---|
| Ctrl + Shift + Y | Approve operation |
| Ctrl + Shift + N | Reject operation |
| Ctrl + Alt + J | Toggle Dynamic Island |

---

## 🧪 Testing

Validate Python source files:

```powershell
python -m py_compile jarvis.py
python -m py_compile core/tool_router.py
python -m compileall core/developer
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

Run the memory access and productivity checks from the project root.

```powershell
python -m unittest test_memory_api test_datetime_parser test_task_manager test_productivity test_reminder_scheduler test_notification_delivery test_productivity_integration
```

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
- Calendar integration and daily briefings (planned)

### Version 6 — Autonomous Development Agent

- Intelligent code generation
- Approval-gated source code modification
- Automated debugging
- Automated software testing
- Git commit assistance
- Dependency management
- Code rollback mechanisms
- Machine learning experiment management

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
- Speech recognition accuracy depends on microphone quality.
- Some developer tools require explicit approval.
- Codebase analysis uses bounded source-file scanning.
- Tool routing and codebase integration are undergoing regression testing.
- Keep the scheduler running for on-time reminders. Missed reminders can be recovered on restart.
- Automatic conversation recording and historical-session recall are not fully integrated.
- Semantic indexes may become stale after source-code changes.
- Local embeddings and speech models can increase RAM usage.
- Autonomous code editing and multi-agent orchestration remain planned.
- The assistant is not fully offline: Groq, Edge TTS and live information services require connectivity.

---

## 🔏 Privacy and Security

JARVIS is designed primarily for personal desktop use.

- API credentials must be stored securely in `.env`.
- Sensitive files should never be committed to GitHub. Exclude `.env`, `storage/`, `vector_db/`, `logs/` and local environments from version control.
- Local operations are subject to approval requirements.
- Ordinary conversation context and approved source-code/tool results may be transmitted to Groq.
- Explicit local memory commands and approved memory results are designed to remain outside Groq conversation history.
- Automatic memory context transmission requires both external-context settings to be enabled.
- SQLite databases and vector indexes are local but are not encrypted by default.
- Memory deletion does not guarantee removal from backups, logs or other copies.
- Approval endpoints are not authenticated; localhost binding alone is not a complete security boundary.
- Internet queries are transmitted to external search providers.
- Credential filtering is best-effort and does not guarantee complete secret detection.
- The local backend should not be exposed publicly without authentication and additional security controls.

---

## 🎯 Project Vision

The long-term objective of J.A.R.V.I.S. is to evolve beyond a conventional voice assistant into a context-aware, proactive and intelligent personal development companion.

The envisioned system will combine persistent memory, semantic codebase understanding, autonomous software engineering, multi-agent collaboration and real-time environmental awareness within a unified desktop experience.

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
- Microsoft Edge TTS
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

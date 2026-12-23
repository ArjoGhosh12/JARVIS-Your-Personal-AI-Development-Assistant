
# 🤖 J.A.R.V.I.S. — Personal AI Development Assistant

> Just A Rather Very Intelligent System

An intelligent, voice-controlled desktop assistant inspired by Iron Man's J.A.R.V.I.S., designed for software developers, desktop automation, real-time information retrieval and everyday productivity.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)
![Groq](https://img.shields.io/badge/Groq-LLM-orange)
![PySide6](https://img.shields.io/badge/PySide6-GUI-green)
![Windows](https://img.shields.io/badge/Windows-11-blue?logo=windows)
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
    A[User Voice] --> B[OpenWakeWord]
    B --> C[Audio Recorder]
    C --> D[Faster Whisper]
    D --> E[Text Normalization]
    E --> F[FastAPI Backend]

    F --> G{Command Routing}

    G --> H[Local Command Handler]
    G --> I[Groq LLM]

    I --> J[Tool Router]

    J --> K[Desktop Automation]
    J --> L[Developer Intelligence]
    J --> M[Live Information]
    J --> N[Internet Research]

    K --> O{Approval Required?}
    L --> O

    O -->|Yes| P[User Confirmation]
    O -->|No| Q[Tool Execution]
    P -->|Approved| Q
    P -->|Rejected| R[Cancellation]

    Q --> S[Response Generation]
    R --> S
    H --> S
    M --> S
    N --> S
    I --> S

    S --> T[Speech Formatter]
    T --> U[Edge TTS]

    F --> V[HUD State Manager]
    V --> W[Dynamic Island]
    V --> X[Interactive Dashboard]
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
│   └── project_services.json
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
│       └── log_analyzer.py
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
├── assets/
├── logs/
└── README.md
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
python -m pip install ddgs tzdata
```

### Step 4 — Configure Environment Variables

Create a `.env` file in the project root.

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
```

Obtain a Groq API key from:

https://console.groq.com/keys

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
| WebSocket | `/ws` | Real-time HUD communication |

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

If the optional integration test scripts have been added:

```powershell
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

Monitor application logs:

```powershell
Get-Content .\logs\island.log -Encoding UTF8 -Tail 50 -Wait
```

---

## 📈 Development Roadmap

### Phase 1 — Core Voice Assistant

- [x] Wake-word detection
- [x] Speech recognition
- [x] Speech synthesis
- [x] LLM integration
- [x] Desktop automation

### Phase 2 — Desktop Experience

- [x] Interactive HUD dashboard
- [x] Dynamic Island
- [x] System telemetry
- [x] Windows startup integration
- [x] Background process management

### Phase 3 — Developer Intelligence

- [x] Project discovery
- [x] Framework detection
- [x] Development service management
- [x] Git intelligence
- [x] Environment inspection

### Phase 4 — Advanced Intelligence

- [x] Real-time weather information
- [x] International time information
- [x] Speech formatting
- [x] Internet research implementation
- [x] Live news implementation
- [x] Codebase analysis implementation
- [x] Python AST analysis
- [x] Development log analysis
- [ ] Internet search reliability improvements
- [ ] Tavily Search API integration
- [ ] Semantic codebase search
- [ ] Codebase RAG
- [ ] Vector-based project knowledge

### Phase 5 — Persistent Memory and Productivity

- [ ] SQLite-based long-term memory
- [ ] Conversation persistence
- [ ] User preference learning
- [ ] Task management
- [ ] Reminders and scheduling
- [ ] Calendar integration
- [ ] Proactive notifications

### Phase 6 — Autonomous Development Agent

- [ ] Intelligent code generation
- [ ] Approval-gated source code modification
- [ ] Automated debugging
- [ ] Automated software testing
- [ ] Git commit assistance
- [ ] Dependency management
- [ ] Code rollback mechanisms
- [ ] Machine learning experiment management

### Phase 7 — Multi-Agent Architecture

- [ ] Research Agent
- [ ] Coding Agent
- [ ] System Monitoring Agent
- [ ] Productivity Agent
- [ ] Planning Agent
- [ ] Agent orchestration
- [ ] MCP integration
- [ ] Autonomous task execution

---

## ⚠️ Current Limitations

- Internet retrieval depends on external search providers.
- DDGS search providers may return empty results.
- Groq API rate limits can affect response times.
- Speech recognition accuracy depends on microphone quality.
- Some developer tools require explicit approval.
- Codebase analysis uses bounded source-file scanning.
- Tool routing and codebase integration are undergoing regression testing.
- Long-term memory and autonomous code editing are not yet implemented.

---

## 🔏 Privacy and Security

JARVIS is designed primarily for personal desktop use.

- API credentials must be stored securely in `.env`.
- Sensitive files should never be committed to GitHub.
- Local operations are subject to approval requirements.
- Approved source code, conversation data and tool results may be transmitted to Groq for processing.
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

Interested in Artificial Intelligence, Large Language Models, Machine Learning, Computer Vision, GPU Computing and intelligent software systems.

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
- The open-source developer community

Inspired by the fictional J.A.R.V.I.S. assistant from the Iron Man franchise. This is an independent personal software project.

---

<p align="center">
    <b>J.A.R.V.I.S.</b><br>
    Engineering Intelligence Beyond Conventional Assistants.<br><br>
    <i>"All systems operational, sir."</i>
</p>

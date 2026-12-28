# O.R.I.O.N.

**Operational Reasoning and Intelligent Orchestration Network**

Beyond assistance. Intelligent orchestration.

Perceive. Reason. Orchestrate.

ORION is a Windows desktop assistant by **Arjo Ghosh**. It combines a voice engine, a Dynamic Island and a local command center. It can manage reminders, retrieve project context, inspect a selected application and prepare software changes for review.

## Architecture

```text
launch_orion.vbs -> start_orion.bat -> launcher.py -> WebView2 command center
                                            |
                                 starts supervisor if needed
                                            v
launch_island.vbs -> start_island.bat -> start_island.py
                                            |
                  +-------------------------+-------------------+
                  v                         v                   v
             orion.py                   main.py          dynamic_island.py
          FastAPI / Uvicorn <---- HTTP voice client      PySide6 + hotkeys
                  |               and HUD updates               |
                  +---------------- HUD / telemetry ------------+
                  |
          explicit local commands -> vision, memory, productivity, engineering
                  |
          ordinary chat -> router -> Groq -> validated calls -> approval / results
                  |
          SQLite stores, registered projects and local Chroma indexes
```

The supervisor owns the backend, voice process and island. The dashboard can attach to the running backend. Closing a dashboard window can leave the island running. Use the desktop exit control to stop managed services before maintenance.

## Windows installation

Use 64-bit Windows, Miniconda under your user profile, WebView2 Runtime and an English (United States) desktop speech recognizer. Install Tesseract with English data for OCR. Set its path in `config/vision_settings.json` if it is outside the default installation directory. Enable microphone access for desktop apps.

For a **fresh installation**, place the project at `C:\Users\MSI\Desktop\orion` and run these commands in a Conda-enabled PowerShell.

```powershell
Set-Location "$HOME\Desktop\orion"
conda create -n orion python=3.12
conda activate orion
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

For an existing installation, keep the original credential values, storage and vector indexes. Skip environment creation when the environment exists. The supplied batch files assume `%USERPROFILE%\miniconda3\envs\orion`. Select that interpreter in VS Code.

| Setting in .env | Purpose |
| --- | --- |
| GROQ_API_KEY | External chat and approved reasoning |
| GROQ_MODEL | Chat model, default openai/gpt-oss-120b |
| ORION_MEMORY_KEY | Private local API access. Use a strong random secret at least 32 characters long on a fresh installation. |
| TAVILY_API_KEY | Research integration |

Review the absolute paths in `config/projects.json` and the configured project services before use. Speech and embedding models may need downloads on first use.

## Launch and dashboards

```powershell
Set-Location "$HOME\Desktop\orion"
conda activate orion
.\start_orion.bat
```

Run `.\start_island.bat` for the island without opening the dashboard. The VBS launchers hide the console. Use `Ctrl+Alt+J` to toggle the island. The optional floating interface uses `start_floating.bat`. Choose one supervisor at a time. For backend-only development use `python orion.py` with the supervisor stopped.

| View | Local URL |
| --- | --- |
| Command center | http://127.0.0.1:8765/ |
| Persistent memory | http://127.0.0.1:8765/memory |
| Tasks, reminders and briefings | http://127.0.0.1:8765/productivity |
| Proactive intelligence | http://127.0.0.1:8765/productivity#intelligence |
| Engineering | http://127.0.0.1:8765/engineering |
| Screen awareness | http://127.0.0.1:8765/vision |
| Backend health | http://127.0.0.1:8765/health |

Private routes require local access and the configured key through the `X-Memory-Key` header. Use the dashboard access controls. Keep the key out of URLs, chat prompts and screenshots.

## Workflows

### Voice intelligence and interruption

During speech, say **stop**, **Orion stop**, **stop speaking**, **wait**, **hold on**, **be quiet**, **that's enough** or **cancel speech**. With the default settings, ORION resumes listening silently. The island's Stop speaking button targets the current playback through local voice telemetry. Neither method cancels running engineering work.

The local Windows English grammar checks overlapping audio from the existing microphone. It estimates speaker bleed from earlier microphone levels and ignores commands near words ORION is estimated to be reading. This is not acoustic echo cancellation. Loud speakers, variable speaking speed and overlapping voices can cause missed commands or false stops. Headphones improve separation. Run `python -m voice.advanced.benchmark_stop` for synthetic onset-to-mock-stop timing. Runtime logs measure the final frame to cancellation and cancellation to cleanup, excluding physical output buffering.

Say **Hey Orion**, pause, then give a command. A Windows speech grammar recognizes completed phrases on the shared microphone stream. The voice engine uses adaptive noise calibration, voice activity detection, faster-whisper transcription, short dialogue context and queued speech. Interruption settings in `config/voice_settings.json` control stop phrases and wake-only interruption. The normal voice uses Edge TTS with Windows speech available locally. Private screen replies use Windows speech. A custom trained ONNX detector requires validation before selection.

### Desktop integration and Dynamic Island

The island displays listening and speaking state, telemetry, notifications, approval prompts and engineering progress. Desktop commands include application launch, browser navigation, media controls and system status. Check `logs/island.log` and `logs/dashboard.log` when startup fails. Close other instances before troubleshooting a busy port or audio device.

### Developer intelligence, project management and codebase RAG

Register project roots and services before asking ORION to open a workspace, report Git status, inspect sources or manage development servers. The codebase indexer discovers supported files, chunks source and stores local embeddings in Chroma. Semantic retrieval can supply relevant code to project reasoning. Refresh the index after renaming or changing source files. Historical chunks can describe earlier versions.

### Persistent memory, productivity and proactive intelligence

Memory records, preferences, conversation records and embeddings use `storage/orion_memory.db`. Notes use `orion_notes.txt` in the user profile. Productivity stores tasks, recurring reminders, notification queues and daily briefing schedules in `storage/orion_productivity.db`. Proactive events, notices and delivery state use `storage/orion_proactive.db`. Configure scheduler startup, notification delivery and daily briefings in the corresponding settings and dashboard. Timely delivery depends on the relevant workers running.

### Screen awareness, browser and editor intelligence

Focus the application first. Ask **What is on my screen?**, **Which tabs are visible?**, **What files are visible?** or **Refresh your screen context**. The Vision dashboard also supports a delayed request so you can switch focus. The usual capture uses the active window in physical monitor coordinates. Broader monitor, region and desktop scopes require explicit selection. The capture indicator appears before acquisition.

Local summaries combine window metadata, accessible controls and Tesseract OCR. Browsers can expose a tab, heading and visible address. Editors can expose a file, language and symbols. Explorer and terminal summaries depend on visible items and output. Use **Clear screen context** to discard cached evidence. A blocked request reports a reason. Check focus, password fields, access privileges and protected content before retrying.

### Code inspection, debugging and autonomous software engineering

Ask **Inspect this code** or **Explain this terminal error**. Python AST checks look for syntax defects, unbound names, call mismatches and suspicious control flow. Other languages have more limited pattern checks. An unambiguous authorized path may be read through engineering policy and compared with local index evidence. OCR alone can omit context. Inspection does not run the displayed program.

After diagnosing a visible issue in a registered project, ask **Prepare a fix**. ORION rechecks the evidence before starting an engineering plan. Review scope, disclosure, proposed patches and test commands in Engineering. The agent tracks progress, approvals, test reports and checkpoints in `storage/orion_engineering.db`. Review interrupted sessions manually.

## Security and privacy

Keep the backend bound to loopback. Treat local clients as trusted. Protect `.env`, logs, memory, indexes and checkpoints. External chat, search and ordinary speech services can receive request content. Check memory context and engineering disclosure settings before using private material.

Explicit vision commands are handled locally outside ordinary chat history. Screenshot upload is disabled by default. External image analysis needs a configured image-capable provider, an image challenge and approval for the specific preview. The default chat model is excluded from screenshot requests. Automated redaction can miss secrets. Review previews before disclosure. Password managers, protected windows and secure desktops are restricted.

## Technology and layout

Python 3.12, FastAPI, Uvicorn, Groq, JSON Schema, PySide6, pywebview, SQLite, ChromaDB, sentence-transformers, sounddevice, faster-whisper, Windows System.Speech, Edge TTS, pywin32, pywinauto, MSS, Pillow, OpenCV and Tesseract support the desktop stack.

```text
orion.py, main.py, launcher.py     API, voice and desktop entry points
start_island.py, dynamic_island.py Supervisor and Qt island
assets/                            Icons
config/                            Identity, policies, registry and worker settings
core/                              Assistant client, routing and project operations
  developer/                       Source analysis, indexing and vector search
  engineering/                     Plans, execution policy, checkpoints and tests
  memory/                          Memory database, retrieval and maintenance
  proactive/                       Events, notices and actions
  productivity/                    Tasks, scheduling, notifications and briefings
  vision/                          Capture, safeguards, evidence and reasoning
desktop/                           Windows integration and widgets
hud/                               Shared status and telemetry
index.html, static/                Main and secondary dashboards
voice/, voice/advanced/            Speech recognition, audio, interruption and telemetry
storage/, vector_db/, logs/        Runtime databases, indexes and diagnostics
test_*.py                          Regression suites and manual integration scripts
```

## Testing and limits

Run the curated offline suite from the repository root with the application stopped.

```powershell
python -B -c "from core.engineering.command_runner import REGRESSION_MODULES as m; import unittest; unittest.main(module=None,argv=['tests',*m])"
python -B test_backend.py
python -B test_memory_database.py
```

Some other test scripts access live APIs, devices, services or project indexes. Review them before running. Mocked tests cannot establish microphone accuracy or behavior across every Windows application. OCR struggles with tiny text, custom canvases and diagrams. UI Automation can time out or expose only part of a page. Static analysis is heuristic and cannot prove the absence of defects.

## Development roadmap

Extend recorded voice and multi-monitor regression coverage, improve language-specific diagnostics and replace deprecated FastAPI startup hooks with lifespan management.

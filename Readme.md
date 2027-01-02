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

## Phase 6.2 | Adaptive Workspace Intelligence and Behavioural Learning

ORION (Operational Reasoning and Intelligent Orchestration Network) discovers development projects and builds a local profile from foreground editor sessions. Open **[Workspace](http://127.0.0.1:8765/workspace)** on the backend machine. Unlock it with the existing `ORION_MEMORY_KEY` (at least 32 characters). The static page contains no workspace data. Both reads and changes at `/api/workspace` require loopback access and `X-Memory-Key`. The key stays in page memory. Lock or reload to discard it. Use Refresh view to see background scan results.

### Restart ORION

Use **Restart ORION** on the command center or unlocked workspace dashboard. Confirm with the local memory key on the command center. The workspace uses its existing authenticated session. The desktop supervisor restarts the backend, voice engine and Dynamic Island. Active tasks may be interrupted. The dashboard waits up to 90 seconds to reconnect. Direct backend launches do not support this control.

### Phase 6.2.2 - Conversational project actions

Voice and **Ask ORION** on the unlocked workspace dashboard share the authenticated `desktop` session. Clients can send a separate `session_id` with the local memory key. The backend keeps up to 32 sessions in RAM. A microphone timeout, wake word or interrupted response does not create a new backend session. Restarting ORION clears short-term state. Say "new conversation" to reset it without deleting saved memory. Say "never mind" or "cancel that" to drop a pending clarification.

The defaults in `config/context_settings.json` keep 30 recent turns and 30 recent entities per type. The idle timeout is 30 minutes. Clarifications expire independently after five minutes. These settings take effect on backend startup. Short ordinary conversational pairs may accompany a tool-free Groq follow-up. Private project results, aliases, local paths and log evidence stay in the local continuation flow. Historical messages cannot authorize execution.

| Example | Behavior |
| --- | --- |
| Open my project in VS Code. / Personal portfolio. | Fills the project slot while keeping the selected application. |
| Open the one using Next.js in VS Code. / The second one. | Uses workspace technology evidence and asks about competing matches. |
| Open the previous project. / No, the other project. | Uses recent references and the last candidate list. |
| Call this project studio. | Saves an explicit alias against the selected registry key. |
| Find my guide.md. / Open the same file in VS Code. | Checks the indexed file identity and current availability before launching. |
| Find my personal portfolio website. / Which project are we discussing? | Names the verified match. If the search returned several projects, ORION asks which one you mean. |
| What was the last tool result? | Recalls the most recent tool reply in this session, including local workspace searches. |
| Continue. | Repeats the outstanding clarification or reports the outcome of an approved, rejected or expired request. |
| Open the project I opened yesterday in VS Code. | Uses recorded local opening events. Filesystem timestamps do not establish an opening. |
| Start its development server. / Open it in Chrome. | Requires approval for startup and checks managed process and port status before browser launch. |
| Check the errors. / Explain the second error. / Stop the server. | Requires approval to read recent service logs or stop a process. Explanations use recognized error categories from that result. |

The local resolver uses configured labels, verified workspace paths, previous names, package metadata, confirmed aliases and bounded directory checks. Matching thresholds and candidate limits are configurable under `entity_resolution`. Descriptions are untrusted search evidence. Alias matches never transfer service permissions. An explicit saved editor preference can supply a missing application. Search and opening events do not establish that an editor finished loading a project.

Voice and dashboard requests resolve project references against the same workspace catalog used by folder, editor, Git and development tools. Opening a project establishes its ID and verified path in the current session. Try "Open my portfolio folder", then "Now for the portfolio site, run its development server". The backend checks the reference locally. If Groq selects a project start tool, the backend also resolves that reference and prepares an approval for the detected command.

Service overrides come from the existing service configuration. Other verified projects can propose an installed Next.js, Vite, React Scripts, webpack or Astro development command, or a detected Python entry point for Django, FastAPI, Flask or Streamlit. ORION reads package manager metadata and lockfiles, checks for a supported script without lifecycle hooks, and presents the project directory and command before execution. Startup checks the managed process tree for an HTTP listener and records its actual URL. "Open it in Chrome", "Check for errors" and "Stop the server" use that service. An unsupported script or ambiguous project requires further configuration or clarification.

Run `python -B -m unittest test_contextual_intelligence test_voice_dialogue test_workspace_intelligence test_filesystem_intelligence` in the ORION environment.

### Phase 6.2.1 - File System Intelligence

The existing FastAPI workspace worker runs under a Windows session mutex. It enumerates mapped drive letters through GetLogicalDrives and GetDriveTypeW, filters by drive type, and checks for changes every minute. It uses the launching user's permissions. The worker walks eligible roots iteratively with os.scandir and a disk-backed SQLite work queue. A project never ends traversal. Independent siblings, nested packages, Git worktrees and projects without Git are eligible. The workspace registry remains the source of project IDs and historical associations.

**Configuration.** Restart the backend after editing JSON. In `config/filesystem_settings.json`, use `drive_discovery.include_fixed_drives` (default on), `include_removable_drives` and `include_network_drives` (both default off). Network support covers mapped drives. Use `exclusions.directory_names` and `exclusions.user_defined_paths` for additional exclusions. The workspace dashboard also saves absolute exclusions. The scanner skips dot directories, protected OS and credential locations, dependency/build trees, detected virtual environments, reparse points and offline placeholders. Some legitimate projects under excluded names will be skipped. Discovery cannot override ACLs. The workspace settings still govern registration, archival grace, activity and learning. Fields describing fixed safety properties in the configuration templates do not enable content collection, execution or link following.

**Storage and recovery.** The local `storage/orion_filesystem.db` uses WAL, indexed case-folded path and parent keys, display paths, physical IDs where available, metadata, availability, observed times and generations. SQLite FTS5 trigram name matching falls back to ordinary SQL when unavailable. Enumeration batches commit incrementally. Readers may see partial coverage during a scan. Only a completed listing and a direct absence check allow a deletion mark. The last successful completion advances when the work queue drains with the scanned roots online. Failed or interrupted runs leave a pending generation for startup recovery. The default interval is 12 hours after completion, configurable through `scanning.reconciliation_interval_hours`. Changes while closed may wait until the next run. Use Rescan to catch up immediately.

**Monitoring.** A recursive overlapped ReadDirectoryChangesW request runs per eligible root using pywin32. Both sides of moves invalidate their parents. Debounced changes refresh immediate listings and queue new or relocated subtrees. A verified directory move can rewrite descendant paths in one transaction. Overflow requests reconciliation of the affected root. Check watch errors and inaccessible locations in the dashboard. A denied root watch may leave a drive dependent on reconciliation. The most recent 40 notifications and access errors are kept in memory. Monitoring settings include `enabled`, `debounce_seconds` and `maximum_pending_events`.

**Search and privacy.** Open the workspace dashboard at `http://127.0.0.1:8765/workspace` and unlock with the existing memory key. File System Intelligence supports drive browsing, 50-row pages, folder scans, exclusions, pause/resume, rebuild and confirmed metadata deletion. Deletion clears the index tables and pauses discovery. It leaves user files, project history and memories intact. Rebuild after excluding a location to remove older metadata. Search uses names, paths, extensions, technology evidence and modification times. Fuzzy fallback considers a bounded pool. File type and research results are candidates, not assertions about contents. Discovery reads only selected dependency manifests (up to 64 KiB per file). No document bodies or file embeddings are stored. Use Check text to authorize a one-time phrase check on a selected UTF-8 .txt, .md or .tex file up to 1 MiB. Only the match result is returned. Existing explicitly authorized project RAG remains separate.

Project evidence includes manifests, build configs, solution files, Git, notebooks, CUDA and supported source layouts. Next.js signals include next.config files, actual dependency keys and next-env.d.ts with app or pages. Names are matched by exact alias first, then descriptive tokens. Multiple matches require disambiguation. A missing project can trigger a targeted recheck. A source file timestamp change during an active, non-idle editor session contributes at most one modification observation per session. Background writes alone do not create development sessions.

* The registry uses SQLite WAL at `storage/orion_workspace.db` by default. It overlays configured paths in memory. The original JSON files stay intact. Automatic entries are available for local listing, opening, screen matching and approved RAG requests. Automatic discovery alone does not grant engineering execution or managed service permissions. Configured projects retain the existing approval rules. The engineering dashboard and commands can use an active configured project. Developer briefings include a workspace count, proactive observations expose monitoring state and the HUD logs local monitoring controls.
* Same-volume moves use volume and directory identity, creation time where available, prior paths and a check of the old location. Manifest fingerprints support change detection. Git presence is recorded without reading remote credentials. Separate clones keep distinct IDs. A cross-volume copy or an ambiguous move may produce a new ID or require manual review. Verified moves redirect configured service working directories under the old root. Command arguments and running processes are left alone. Affected RAG indexes are flagged stale until a complete authorized refresh. ORION never migrates or deletes old vectors automatically.
* Missing projects are checked again after `deletion_grace_period_seconds` (120 by default). The worker needs a matching volume and accessible ancestor. A missing root, offline drive or access error can defer archival. Archival preserves metadata, previous paths and memory. It never removes project files.

### Activity, learning and privacy

Windows foreground process metadata and the screen-awareness editor matcher identify uniquely matched editor workspaces. The activity tracker samples every 30 seconds by default and uses Windows last-input timing. Only consecutive samples with fresh input receive credit. Changing projects, losing focus, throttling or reaching the idle threshold (300 seconds) breaks continuity. Brief switches, custom editor titles and terminal-only work can be missed. Durations are estimates. A language or framework receives the time of a session on a project using it, so these totals can overlap.

The workspace worker stores project metadata, session times, editor labels and authorized links. It does not store window titles, source text, screenshots, input contents, clipboard data, browser history, raw commands or Git remote URLs. Manifest text is untrusted and processed locally. The database contains private paths and is protected by the local account's file permissions. No developer profile is appended to general external model requests.

The local profile uses up to 5,000 recent qualifying sessions and 500 solution links. Each observation has a 30-day half-life. Confidence is decayed weight divided by weight plus one. Defaults require five observations and 0.75 confidence. Workflows describe editor/project pairings and switches. The graph combines persisted SQLite relationships and derived preferences. Explore a node and click either endpoint to navigate. The display limits observed relationships to 1,000 groups. Duplicate display names can be ambiguous.

* Correct an inference to specify a workspace preference. Forget suppresses that value during recomputation. Existing explicit memory values for `preferred_editor`, `preferred_language` and `preferred_framework` take precedence and remain managed in Memory.
* Link an existing solution memory UUID to a project and error category in the dashboard. After an authorized screen diagnosis, ask about the error to retrieve a matching solution reference. Only existing screen context is consulted. No new capture is requested. Recommendations never execute actions.
* Pause stops monitoring. Disabling learning suppresses inference while allowing session records to continue. Re-enabling learning can use retained sessions. Set retention from 1 to 365 days (default 30). Confirming a shorter period prunes old sessions, events and solution links immediately. Clear history requires confirmation and removes those records, while preserving project records, explicit preferences, suppression choices and the original memories. Dashboard settings persist across restarts. Configuration file changes take effect on the next normal backend start.
* CPU and working-set growth targets in `performance` reduce batch rates under load. The worker checks HUD voice state between batches and yields during active speech. These are soft targets. CPU and RSS measurements include the backend process. The dashboard also reports database size, scan duration, queue size and watch failures.

### Local voice commands

Workspace commands use the authenticated local chat route and private speech before general model reasoning.

| Purpose | Example phrases |
| --- | --- |
| Discovery | What projects do I have? / Discover all my projects. / Refresh your workspace knowledge. |
| Context | Which project am I working on? / Where is my latest project? / Which projects use FastAPI? |
| Activity | Which projects did I work on today? / Which project was I working on yesterday? / Show my development activity. |
| Profile | Show my developer profile. / What have you learned about my coding habits? / What technologies do I use most? / What programming languages do I frequently use? |
| Recall | Have I encountered this error before? |
| Controls | Open workspace dashboard. / Pause workspace monitoring. / Resume workspace monitoring. |
| Deletion | Clear my development activity history. / Forget this learned pattern. |

To clear history, follow the prompt with **Confirm clear my development activity history** within 30 seconds. After a single inferred result, request Forget within one minute and confirm with **Confirm forget this learned pattern** within 30 seconds. Use the dashboard when several patterns match.

| Filesystem task | Example phrases |
| --- | --- |
| Projects | Find my personal portfolio website. / Where are my projects? / Find all my Next.js projects. / Which projects have I recently modified? |
| Metadata | Find my resume. / Find my research papers. / Find all my CUDA files. / What files did I create today? |
| Reconciliation | Scan my laptop. / Refresh your filesystem knowledge. / When did you last scan my laptop? / How many files have you indexed? |
| Controls | Pause filesystem monitoring. / Resume filesystem monitoring. / Open filesystem dashboard. / Show me my laptop folder structure. |

Speech lists up to five paths. Use the dashboard for additional results. Recent queries use a 30-day window. File timestamps alone cannot establish who made a change.

Run `python -B -m unittest test_workspace_intelligence test_filesystem_intelligence` in the ORION environment. The tests use temporary projects, mocked foreground observations, isolated SQLite databases and a Windows-only change notification check.

## Development roadmap

Follow-up work includes additional editor title formats, user-reviewed cross-volume identity recovery and longer laptop battery and voice latency measurements.

Extend recorded voice and multi-monitor regression coverage, improve language-specific diagnostics and replace deprecated FastAPI startup hooks with lifespan management.

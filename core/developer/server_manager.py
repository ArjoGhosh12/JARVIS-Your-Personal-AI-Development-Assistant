
import json
import re
import sys
import http.client
from urllib.parse import urlsplit
import os
import shutil
import socket
import subprocess
import threading
import time
import webbrowser

from pathlib import Path

import psutil


BASE_DIR = Path(__file__).resolve().parents[2]

CONFIG_PATH = (
    BASE_DIR / "config" / "project_services.json"
)

LOG_DIR = BASE_DIR / "logs" / "development"

LOG_DIR.mkdir(parents=True, exist_ok=True)


class ServerManager:

    ready_timeout = 45

    def __init__(self):

        self.processes = {}
        self.lock = threading.RLock()

    def load_config(self):

        from core.workspace.project_registry import relocate
        return relocate(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))

    def temporary(self, project):
        with self.lock:
            entry = self.processes.get(f"{project}/local-dev")
            return entry.get("temporary") if entry else None

    def preview(self, project, root):
        """Only a fixed local CLI invocation is eligible for one-time approval."""
        from core.workspace.drive_monitor import plain
        from core.workspace.project_fingerprint import identity
        from .service_detector import package_manager, detect_services
        from core.context.project_resolver import verified_project
        try:
            project,item = verified_project(project)
        except ValueError:
            return None
        if Path(item["path"])!=root:
            return None
        for name,services in self.load_config().items():
            if name.casefold()==project.casefold() or any(
                    Path(v.get("cwd","")).is_relative_to(root) for v in services.values()):
                return None
        try:
            manifest = root/"package.json"
            port = None
            manager = "python"
            probe_path = "/"
            if manifest.is_file():
                if not plain(manifest) or manifest.stat().st_nlink!=1 or manifest.stat().st_size>65536:
                    return None
                with manifest.open("rb") as handle:
                    package = json.loads(handle.read(65537))
                manager = package_manager(package,root)
                scripts = package.get("scripts",{})
                script = next((n for n in ("dev","start:dev","serve","start") if n in scripts),None)
                if not manager or not script or any(h+script in scripts for h in ("pre","post")):
                    return None
                match = re.fullmatch(r"(next dev|vite|react-scripts start|webpack serve|astro dev)"
                                     r"(?: (?:--port[= ]|-p )(\d{1,5}))?",scripts[script])
                if not match:
                    return None
                framework,explicit = match.groups()
                if framework=="next dev":
                    probe_path = "/_next/static/development/_buildManifest.js"
                if explicit:
                    port = int(explicit)
                    if not 1<=port<=65535:
                        return None
                entry = {"next dev":"next/dist/bin/next","vite":"vite/bin/vite.js",
                         "react-scripts start":"react-scripts/bin/react-scripts.js",
                         "webpack serve":"webpack/bin/webpack.js","astro dev":"astro/astro.js"}[framework]
                cli = root/"node_modules"/entry
                if not cli.is_file() or cli.resolve()!=cli or not plain(cli):
                    return None
                binary = shutil.which(manager)
                if not binary or Path(binary).resolve().is_relative_to(root):
                    return None
                args = [] if framework=="react-scripts start" else [
                    "--hostname" if framework=="next dev" else "--host","127.0.0.1"]
                if args and manager=="npm":
                    args.insert(0,"--")
                command = [binary,"run",script,*args]
                label = f"{manager} run {script} ({scripts[script]})"
                paths = [manifest,cli,Path(binary)]
            else:
                options = [r for r in detect_services(root,python_only=True) if r["type"]=="python"]
                if len(options)!=1:
                    return None
                spec = options[0]["command"][1:]
                python = root/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
                python = python if python.is_file() else Path(sys.executable)
                if spec[0]=="manage.py":
                    cli = root/"manage.py"
                    spec += ["127.0.0.1:0","--noreload"]
                elif spec[:2]==["-m","uvicorn"]:
                    cli = root/(spec[2].split(":")[0]+".py")
                    spec = spec[:3]+["--host","127.0.0.1","--port","0"]
                elif spec[:2]==["-m","flask"]:
                    cli = root/(spec[3].split(":")[0]+".py")
                    spec += ["run","--host","127.0.0.1","--port","0","--no-reload"]
                elif spec[:2]==["-m","streamlit"]:
                    cli = root/spec[3]
                    spec += ["--server.address=127.0.0.1","--server.headless=true"]
                else:
                    return None
                if not plain(cli) or cli.resolve()!=cli:
                    return None
                paths = [cli,python]
                label = "python "+" ".join(spec)
                command = [str(python),*spec]
            return dict(enabled=True,cwd=str(root),port=port,url=None,manager=manager,
                        command=command,label=label,probe_path=probe_path,
                        stamp=[(identity(p),p.stat().st_mtime_ns) for p in paths])
        except (OSError,ValueError,AttributeError,TypeError,RecursionError):
            return None

    def get_service(self, project, service):
        if not isinstance(project,str) or Path(project).is_absolute():
            from core.context.project_resolver import verified_project
            project,_ = verified_project(project)
        if service=="local-dev":
            temporary = self.temporary(project)
            if temporary:
                return project,service,temporary

        config = self.load_config()

        for project_name, services in config.items():

            if project_name.casefold() != project.casefold():
                continue

            for service_name, details in services.items():

                if service_name.casefold() == service.casefold():

                    return project_name, service_name, details

        raise ValueError(
            f"Unknown service: {project}/{service}"
        )

    def port_is_open(self, port):

        if port is None:
            return False

        with socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        ) as sock:

            sock.settimeout(0.5)

            return sock.connect_ex(
                ("127.0.0.1", int(port))
            ) == 0

    def resolve_command(self, command):

        command = list(command)

        executable = shutil.which(command[0])

        if executable is None:
            raise FileNotFoundError(
                f"Executable not found: {command[0]}"
            )

        command[0] = executable

        return command

    def start(self, project, service, *, approved_preview=None):
        if approved_preview is not None:
            from core.context.project_resolver import verified_project
            project,_ = verified_project(project)
        with self.lock:
            if approved_preview is not None:
                config = self.preview(project,Path(approved_preview["cwd"]))
                if service!="local-dev" or config!=approved_preview:
                    return {"success":False,"message":"The proposed development command changed. Request it again."}
            else:
                project, service, config = self.get_service(project,service)
                if config.get("stamp"):
                    return {"success":False,"message":"A fresh one-time approval is required."}

            key = f"{project}/{service}"

            if not config.get("enabled", False):
                return {
                    "success": False,
                    "message": "Service configuration is not enabled."
                }

            existing = self.processes.get(key)

            if existing and existing["process"].poll() is None:

                return {
                    "success": False,
                    "message": f"{key} is already running."
                }

            cwd = Path(config["cwd"])

            if not cwd.is_dir():

                return {
                    "success": False,
                    "message": f"Directory not found: {cwd}"
                }

            port = config.get("port")

            if port and self.port_is_open(port):

                return {
                    "success": False,
                    "message": f"Port {port} is already occupied."
                }

            command = self.resolve_command(
                config["command"]
            )

            log_file = LOG_DIR / (
                f"{project}_{service}.log"
            )

            with open(
                log_file,
                "a",
                encoding="utf-8"
            ) as output:

                output.write(
                    f"\n--- Starting {key} ---\n"
                )

                output.flush()

                log_start = output.tell()
                process = subprocess.Popen(
                    command,
                    cwd=str(cwd),
                    env=({**os.environ,"COREPACK_ENABLE_NETWORK":"0","COREPACK_ENABLE_AUTO_PIN":"0",
                          "npm_config_offline":"true","YARN_ENABLE_NETWORK":"0","BUN_INSTALL_AUTO":"disable",
                          "HOST":"127.0.0.1","BROWSER":"none"} if approved_preview else None),
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    shell=False,
                    creationflags=(
                        subprocess.CREATE_NEW_PROCESS_GROUP
                        if os.name == "nt"
                        else 0
                    )
                )

            try:
                created = psutil.Process(process.pid).create_time()
            except (psutil.Error,TypeError):
                created = None
            self.processes[key] = {
                "process": process,
                "temporary": approved_preview,
                "created":created, "cwd":str(cwd), "expected_url":config.get("url"),
                "expected_port":port, "web":bool(approved_preview or config.get("url") or port is not None),
                "log_start": log_start,
                "project": project,
                "service": service,
                "pid": process.pid,
                "port": port,
                "url": config.get("url"),
                "log_file": str(log_file),
                "started_at": time.time()
            }

            entry = self.processes[key]

        from core.context.session_context import current, trace
        state = current.get()
        trace("SERVER_PROCESS_STARTED","managed_process")
        started = time.monotonic()
        notified = False
        deadline = started + self.ready_timeout
        while True:
            row = self.inspect(key,entry)
            if not row["running"]:
                return dict(row,success=False,failure_code="process_exit",message=f"{key} exited before readiness (code {row['exit_code']}).")
            cancelled = state and state.cancel_start.is_set()
            if not cancelled and created and (row["ready"] or not entry["web"]):
                return dict(row,success=True,message=f"Started {key}. "+(row["url"] or "Process is running."))
            if cancelled or not created or time.monotonic()>=deadline:
                reason = "cancelled" if cancelled else "readiness timeout" if created else "unknown process identity"
                with self.lock:
                    stopped = self.processes.get(key) is entry and self.stop(project,service)["success"]
                return dict(row,success=False,failure_code=reason,message="Server startup failed ("+reason+"). "+
                            ("Process stopped." if stopped else "Could not verify shutdown."))
            if state and not notified and time.monotonic()-started>=2:
                from hud.state import hud_state
                hud_state.update("EXECUTING","Checking the local server for readiness")
                notified = True
            time.sleep(.25)

    def inspect(self,key,entry):
        """A log line is a hint. Require a live owned listener and an HTTP response."""
        process = entry["process"]
        running = process.poll() is None
        row = dict(name=key,cwd=entry.get("cwd"),pid=entry["pid"],created=entry["created"],running=running,
                   exit_code=process.returncode,log_file=entry["log_file"],port=None,url=None,
                   port_open=False,ready=False,uptime_seconds=round(time.time()-entry["started_at"]) if running else 0)
        if not running or not entry["created"]:
            return row
        try:
            owner = psutil.Process(process.pid)
            if owner.create_time()!=entry["created"]:
                row.update(running=False,exit_code=process.poll())
                return row
            if not entry["web"]:
                return row
            ports = set()
            for proc in [owner,*owner.children(recursive=True)]:
                try:
                    for conn in proc.net_connections(kind="tcp"):
                        if conn.status==psutil.CONN_LISTEN and conn.laddr.ip in ("0.0.0.0","127.0.0.1","::","::1"):
                            ports.add((conn.laddr.port,"::1" if conn.laddr.ip=="::1" else "127.0.0.1"))
                except (psutil.NoSuchProcess,psutil.AccessDenied):
                    continue
            if not ports:
                return row
            with open(entry["log_file"],"rb") as stream:
                stream.seek(max(entry["log_start"],os.fstat(stream.fileno()).st_size-8192))
                output = stream.read(8192).decode("utf8","replace")
            hints = re.findall(r"http://(?:localhost|127\.0\.0\.1|\[::1\]):(\d{1,5})",output)
            preferred = int(hints[-1]) if hints else entry["expected_port"]
            expected = urlsplit(entry["expected_url"] or "")
            for port,host in sorted(ports,key=lambda pair:pair[0]!=preferred)[:5]:
                if len({p for p,_ in ports})>1 and port!=preferred:
                    continue
                connection = http.client.HTTPConnection(host,port,timeout=.75)
                try:
                    # Probe the Next.js dev manifest without compiling the home page.
                    probe_path = (entry.get("temporary") or {}).get("probe_path")
                    connection.request("HEAD",probe_path or expected.path or "/")
                    response = connection.getresponse()
                    if response.status>=500 or process.poll() is not None:
                        continue
                    address = "[::1]" if host=="::1" else host
                    row.update(ready=True,port_open=True,port=port,
                               url=f"http://{address}:{port}{expected.path}")
                    break
                except (OSError,http.client.HTTPException):
                    continue
                finally:
                    connection.close()
        except psutil.NoSuchProcess:
            # The owned child can exit between poll() and the listener lookup.
            exit_code = process.poll()
            row.update(running=exit_code is None,exit_code=exit_code)
        except (psutil.Error,OSError,ValueError):
            pass
        return row

    def stop(self, project, service):

        with self.lock:

            project, service, _ = self.get_service(
                project, service
            )

            key = f"{project}/{service}"

            entry = self.processes.get(key)

            if not entry:

                return {
                    "success": False,
                    "message": "No managed process found."
                }

            process = entry["process"]

            if process.poll() is None:

                try:

                    parent = psutil.Process(process.pid)

                    if entry.get("created")!=parent.create_time():
                        return {"success":False,"message":"Process identity changed. Stop refused."}
                    children = parent.children(
                        recursive=True
                    )

                    parent.terminate()

                    for child in children:

                        try:
                            child.terminate()

                        except psutil.NoSuchProcess:
                            pass

                    _, alive = psutil.wait_procs(
                        children + [parent],
                        timeout=5
                    )

                    for item in alive:

                        try:
                            item.kill()

                        except psutil.NoSuchProcess:
                            pass

                except psutil.NoSuchProcess:
                    pass

            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                return {"success":False,"message":"Process shutdown could not be verified."}
            self.processes.pop(key, None)

            return {
                "success": True,
                "message": f"Stopped {key}."
            }

    def restart(self, project, service, *, approved_preview=None):
        if service=="local-dev" and not approved_preview and self.temporary(project):
            return {"success":False,"message":"A fresh one-time approval is required."}
        if approved_preview and self.preview(project,Path(approved_preview["cwd"]))!=approved_preview:
            return {"success":False,"message":"Project changed. Request a new approval."}
        stopped = self.stop(project,service)
        if not stopped.get("success"):
            return stopped
        return self.start(project,service,approved_preview=approved_preview)

    def status(self):
        with self.lock:
            entries = list(self.processes.items())
        return [self.inspect(key,entry) for key,entry in entries]

    def open_website(self, project, service):
        project,service,_ = self.get_service(project,service)
        url = next((r["url"] for r in self.status() if r["name"]==f"{project}/{service}" and r["ready"]),None)
        if not url:
            return {"success":False,"message":"No verified website is ready."}
        opened = webbrowser.open(url)

        return {
            "success": opened,
            "url": url
        }

    def read_logs(self, project, service, lines=30):

        project, service, _ = self.get_service(
            project, service
        )

        log_file = LOG_DIR / (
            f"{project}_{service}.log"
        )

        if not log_file.is_file():
            return "No logs available."

        lines = max(1, min(int(lines), 100))

        with log_file.open("rb") as file:

            file.seek(0, os.SEEK_END)

            size = file.tell()

            with self.lock:
                entry = self.processes.get(f"{project}/{service}",{})
                start = entry.get("log_start",0)
            file.seek(max(0, size - 65536, start if start<=size else 0))

            content = file.read().decode(
                "utf-8",
                errors="replace"
            )

        return "\n".join(
            content.splitlines()[-lines:]
        )

    def stop_all(self):

        with self.lock:

            results = []

            for entry in list(self.processes.values()):

                results.append(self.stop(
                    entry["project"],
                    entry["service"]
                ))

            return results


server_manager = ServerManager()

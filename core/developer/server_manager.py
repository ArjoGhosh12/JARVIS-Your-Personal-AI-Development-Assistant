
import json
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

    def __init__(self):

        self.processes = {}
        self.lock = threading.RLock()

    def load_config(self):

        return json.loads(
            CONFIG_PATH.read_text(encoding="utf-8")
        )

    def get_service(self, project, service):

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

    def start(self, project, service):

        with self.lock:

            project, service, config = self.get_service(
                project, service
            )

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

            if self.port_is_open(port):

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

                process = subprocess.Popen(
                    command,
                    cwd=str(cwd),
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

            self.processes[key] = {
                "process": process,
                "project": project,
                "service": service,
                "pid": process.pid,
                "port": port,
                "url": config.get("url"),
                "log_file": str(log_file),
                "started_at": time.time()
            }

            return {
                "success": True,
                "message": f"Started {key}. Checking readiness is still required.",
                "pid": process.pid,
                "port": port,
                "log_file": str(log_file)
            }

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

            self.processes.pop(key, None)

            return {
                "success": True,
                "message": f"Stop requested for {key}."
            }

    def restart(self, project, service):

        with self.lock:

            self.stop(project, service)

            return self.start(project, service)

    def status(self):

        with self.lock:

            results = []

            for key, entry in self.processes.items():

                running = entry["process"].poll() is None

                port_open = self.port_is_open(
                    entry["port"]
                )

                results.append({
                    "name": key,
                    "pid": entry["pid"],
                    "running": running,
                    "port": entry["port"],
                    "port_open": port_open,
                    "exit_code": entry["process"].poll(),
                    "url": entry["url"],
                    "log_file": entry["log_file"],
                    "uptime_seconds": round(
                        time.time() - entry["started_at"]
                    ) if running else None
                })

            return results

    def open_website(self, project, service):

        _, _, config = self.get_service(
            project, service
        )

        url = config.get("url")

        if not url:

            return {
                "success": False,
                "message": "No website configured."
            }

        if not self.port_is_open(config.get("port")):

            return {
                "success": False,
                "message": "Development port is not responding."
            }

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

            file.seek(max(0, size - 65536))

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

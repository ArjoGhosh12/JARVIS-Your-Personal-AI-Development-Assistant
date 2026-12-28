import ctypes
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from .execution_policy import BASE_DIR, CFG, redact, require

PYTHON = str(Path(sys.executable).resolve())
# This repository also has live desktop and model demos named test_*.py.
# Never import those during ORION regression runs.
REGRESSION_MODULES = (
    "test_productivity_dashboard", "test_task_manager", "test_productivity",
    "test_notification_delivery", "test_daily_briefing", "test_productivity_integration",
    "test_orion_backend", "test_orion_identity", "test_intelligent_screen_analysis", "test_screen_awareness",
    "test_advanced_voice", "test_voice_dialogue", "test_voice_interruption",
    "test_memory_api", "test_datetime_parser", "test_reminder_scheduler",
    "test_proactive_intelligence", "test_engineering_agent",
)
COMMANDS = {
    "ORION unittest": [PYTHON, "-E", "-s", "-B", "-m", "unittest", *REGRESSION_MODULES],
    "pytest": [PYTHON, "-I", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
    "unittest": [PYTHON, "-I", "-B", "-m", "unittest", "discover", "-v"],
}


def attach(process):
    """Assign suspended Windows process before allowing its first instruction."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = ctypes.c_void_p
    job = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    handle = ctypes.c_void_p(int(process._handle))
    try:
        require(job.value and kernel.AssignProcessToJobObject(job, handle), "Job assignment failed")
        # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE on 64-bit Windows
        limits = ctypes.create_string_buffer(144)
        ctypes.c_uint32.from_buffer(limits, 16).value = 0x2000
        require(kernel.SetInformationJobObject(job, 9, limits, len(limits)))
        require(ctypes.WinDLL("ntdll").NtResumeProcess(handle) == 0)
    except Exception:
        process.kill()
        kernel.CloseHandle(job)
        raise
    return lambda: kernel.CloseHandle(job)


def verdict(code, output):
    if code == 5 and re.search(r"\b[1-9]\d* skipped\b", output):
        return "skipped"
    if code == 5 and "no tests ran" in output:
        return "unexecuted"
    if code:
        return "failed"
    counts = re.search(r"Ran (\d+) tests?", output)
    skipped = re.search(r"skipped=(\d+)", output)
    if counts and counts[1] == "0":
        return "skipped" if skipped else "unexecuted"
    if counts and skipped and counts[1] == skipped[1]:
        return "skipped"
    if counts or re.search(r"\b[1-9]\d* passed\b", output):
        return "passed"
    return "skipped" if "skipped" in output else "unexecuted"


def run(root, command, cancel, timeout):
    require(command in COMMANDS.values() and CFG["terminal"]["enabled"] and CFG["testing"]["enabled"])
    require((root == BASE_DIR) == (command == COMMANDS["ORION unittest"]),
            "Test plan changed. Analyze again.")
    require(root.is_dir() and root == root.resolve() and not cancel.is_set())
    if timeout <= 0:
        raise TimeoutError()
    limit = CFG["terminal"]["maximum_output_characters"]
    start = time.monotonic()
    timeout = min(timeout, CFG["terminal"]["timeout_seconds"], CFG["testing"]["maximum_test_runtime_seconds"])
    win = os.name == "nt"
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "USERPROFILE", "HOME", "LANG",
        "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "COMSPEC", "PATHEXT"}}
    process = subprocess.Popen(command, cwd=root, shell=False, env=env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               creationflags=0x08000004 if win else 0, start_new_session=not win)
    buffers = [bytearray(), bytearray()]

    def drain(stream, data):
        with stream:
            while block := stream.read1(4096):
                data.extend(block)
                del data[:-limit]

    def terminate():
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    status = None
    with process:
        stop = attach(process) if win else terminate
        threads = [threading.Thread(target=drain, args=pair, daemon=True)
                   for pair in zip((process.stdout, process.stderr), buffers)]
        try:
            for thread in threads:
                thread.start()
            while process.poll() is None:
                if cancel.wait(.05):
                    status = "cancelled"
                    break
                if time.monotonic()-start >= timeout:
                    status = "timed-out"
                    break
        finally:
            stop()
            process.wait(timeout=5)
            for thread in threads:
                thread.join(1)
    stdout, stderr = [redact(data.decode("utf8", "replace"))[-limit:] for data in buffers]
    return dict(status=status or verdict(process.returncode, stdout+"\n"+stderr),
                exit_code=process.returncode, seconds=round(time.monotonic()-start, 3),
                stdout=stdout, stderr=stderr)

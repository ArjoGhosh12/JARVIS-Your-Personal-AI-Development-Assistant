from importlib.util import find_spec
from pathlib import Path
from .command_runner import COMMANDS, run
from .execution_policy import BASE_DIR
from .debugging_agent import diagnose


def proposed_runner(info, root):
    if Path(root) == BASE_DIR:
        return "JARVIS unittest"
    runners = info.get("runners", [])
    if "pytest" in runners and find_spec("pytest") is not None:
        return "pytest"
    if "unittest" in runners:
        return "unittest"
    return None


def execute(task, root, stop, timeout):
    result = run(root, task["plan"]["commands"][0], stop, timeout)
    task["test"] = result
    task["reports"].append(result)
    task["debug"] = diagnose(result["stderr"]+"\n"+result["stdout"])
    return result

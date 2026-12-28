import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import approval_policy, checkpoint_manager, rollback_manager, debugging_agent
from .code_generator import disclosure
from . import test_runner
from .task_manager import event, create_task
from .session_manager import recover
from .execution_policy import CFG, digest, read, require, root_for, safe
from .patch_engine import build
from .repository_analyzer import analyze
from .review_agent import review
from .task_planner import plan


class Agent:
    def __init__(self, store, prompt, provider=None):
        self.store, self.prompt, self.provider = store, prompt, provider
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="engineering")
        self.active = None
        recover(store)

    def create(self, project, objective, scope):
        require(safe(objective) and len(objective.strip()) >= 4 and len(objective) <= 800)
        require(len(scope) <= 10 and len(set(n.casefold() for n in scope)) == len(scope))
        root = root_for(project)
        for name in scope:
            read(root, name)
        task = create_task(project, root, objective, scope)
        return self.submit(task["id"], "analyze", initial=task)

    def cancel(self, key):
        with self.lock:
            if key == self.active:
                self.stop.set()
                return
            task = self.store.get(key)
            require("approval" in task)
            task.pop("approval")
            task.pop("disclosure", None)
            event(task, "Cancelled")
            self.store.save(task)

    def sessions(self):
        # Expire idle proposals on demand without a timer or a second worker.
        with self.lock:
            rows = self.store.sessions()
            changed = False
            for row in rows:
                if (row["state"] != "Awaiting approval" or row["id"] == self.active
                        or time.time() - row["updated"] < 300):
                    continue
                task = self.store.get(row["id"])
                if task.get("approval", {}).get("expires", 0) <= time.time():
                    task.pop("approval", None)
                    task.pop("disclosure", None)
                    event(task, "Failed", "Approval expired. Prepare a fresh proposal.")
                    self.store.save(task)
                    changed = True
            return self.store.sessions() if changed else rows

    def submit(self, key, op, token="", proposal=None, initial=None):
        with self.lock:
            require(CFG["enabled"] and not self.active, "Engineering busy")
            task = initial or self.store.get(key)
            require(task["iterations"] < CFG["agent"]["maximum_iterations"] or op in ("rollback","approve"),
                    "Iteration limit reached")
            if op == "approve":
                require(token and task.get("approval", {}).get("id") == token)
            else:
                require("approval" not in task, "Resolve pending proposal first")
                if op != "analyze":
                    require(task.get("plan"), "Analyze the project first")
                if op != "rollback":
                    task["iterations"] += 1
            self.store.save(task)
            self.active = key
            self.stop = threading.Event()
            self.future = self.pool.submit(self.work, task, op, token, proposal)
            return key

    def work(self, task, op, token, proposal):
        deadline = time.monotonic()+CFG["agent"]["task_timeout_seconds"]

        def check():
            if self.stop.is_set():
                raise InterruptedError()
            if time.monotonic() >= deadline:
                raise TimeoutError()

        def save():
            self.store.save(task)

        def progress(state, detail=""):
            event(task, state, detail)
            save()

        def offer(action):
            check()
            approval_policy.issue(task, action)
            progress("Awaiting approval", action)

        def verify(names):
            for name in names:
                check()
                require(digest(read(root, name)) == task["evidence"]["sample"][name],
                        "Source changed. Analyze again.")

        def preview(data):
            check()
            require(CFG["file_editing"]["enabled"] and not task["checkpoint"])
            verify(task["scope"])
            task["patch"] = build(root, data, task["scope"])
            task["review"] = review({p["path"]:p["diff"] for p in task["patch"]})
            offer("apply")

        try:
            check()
            root = root_for(task["project"])
            require(str(root) == task["root"])
            if op == "analyze":
                require(not task["checkpoint"], "Start a fresh session for new changes")
                for field in ("plan", "evidence", "review", "debug"):
                    task.pop(field, None)
                task["test"] = {"status":"unexecuted"}
                task["patch"] = []
                progress("Analyzing")
                task["evidence"] = analyze(root, task["objective"], task["scope"], check)
                check()
                progress("Planning")
                task["plan"] = plan(task)
                progress("Reviewing")
                task["review"] = review(task["evidence"]["git"].get("diff", {}))
                if "error" in task["objective"].lower():
                    task["debug"] = debugging_agent.managed(task["project"])
            elif op == "patch":
                return preview(proposal)
            elif op == "generate":
                require(self.provider and CFG["code_generation"]["enabled"]
                        and CFG["code_generation"]["allow_external_model"] and not task["checkpoint"])
                require(len(task["objective"].split()) >= 3 and task["objective"].strip().lower()
                        not in {"fix the bug", "make it better", "fix this issue"}, "Clarify expected behaviour")
                verify(task["scope"])
                task["disclosure"] = disclosure(task, root)
                return offer("disclose")
            elif op == "test":
                require(task["plan"]["commands"] == plan(task)["commands"], "Test plan changed. Analyze again.")
                require(task["plan"]["commands"] and CFG["testing"]["enabled"] and CFG["terminal"]["enabled"])
                verify(task["evidence"]["sample"])
                task["test"] = {"status":"unexecuted"}
                return offer("test")
            elif op == "rollback":
                require(CFG["rollback"]["enabled"] and any(e["status"]=="applied" for e in task["checkpoint"]))
                return offer("rollback")
            elif op == "approve":
                progress("Awaiting approval", "Say approved or not approved after the prompt, or press Ctrl+Shift+Y / N within 30 seconds")
                action = approval_policy.consume(task, token, save, self.prompt)
                check()
                require(root_for(task["project"]) == root)
                if action == "disclose":
                    payload = task.pop("disclosure")
                    require(CFG["code_generation"]["allow_external_model"] and payload == disclosure(task, root))
                    progress("Planning", "Generating proposal")
                    return preview(self.provider.generate(payload))
                if action == "apply":
                    require(CFG["file_editing"]["enabled"] and not task["checkpoint"])
                    task["test"] = {"status":"unexecuted"}
                    task.pop("debug", None)
                    progress("Executing")
                    checkpoint_manager.apply(task, root, save, check)
                elif action == "rollback":
                    require(CFG["rollback"]["enabled"])
                    task["test"] = {"status":"unexecuted"}
                    task.pop("debug", None)
                    progress("Executing", "Restoring checkpoint")
                    rollback_manager.restore(task, root, save, check)
                    return progress("Rolled back")
                elif action == "test":
                    require(task["plan"]["commands"] == plan(task)["commands"], "Test plan changed. Analyze again.")
                    verify(task["evidence"]["sample"])
                    progress("Testing")
                    result = test_runner.execute(task, root, self.stop, deadline-time.monotonic())
                    check()
                    progress("Reviewing")
                    if result["status"] != "passed":
                        return progress("Failed", "Tests "+result["status"])
                else:
                    raise ValueError()
                if action != "test":
                    progress("Reviewing", action)
            else:
                raise ValueError()
            check()
            operation = action if op == "approve" else op
            progress("Completed", operation+" finished. Acceptance requires human review.")
        except Exception as error:
            task.pop("approval", None)
            task.pop("disclosure", None)
            detail = "Operation refused or failed. Check scope, Git status and checkpoint history."
            if type(error) is ValueError and str(error) in {
                "Clarify expected behaviour",
                "Test plan changed. Analyze again.",
                "Source changed. Analyze again.", "Uncommitted changes", "Staged changes",
                "Expected one exact match", "Approval denied or expired", "Rollback conflict",
                "File changed during review", "Expired or mismatched proposal", "Patch too large",
                "Untracked or missing file", "Existing files require Git", "Select smaller source files"}:
                detail = str(error)
            if isinstance(error, TimeoutError):
                detail = "Time limit exceeded"
            progress("Cancelled" if self.stop.is_set() else "Failed", detail)
        finally:
            with self.lock:
                self.active = None

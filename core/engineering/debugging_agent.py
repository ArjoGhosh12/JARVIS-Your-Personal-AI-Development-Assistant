import re
import time
from .execution_policy import safe


def diagnose(text):
    findings = []
    for line in text.splitlines()[-160:]:
        if not safe(line):
            continue
        for pattern, hypothesis, fix in [
            ("ModuleNotFoundError", "Missing dependency or wrong interpreter", "Check imports and environment, then rerun import test"),
            ("AssertionError|FAILED ", "Observed result differs from expected", "Compare inputs and expected output, reproduce the failing case"),
            ("Address already in use|EADDRINUSE", "Port conflict", "Verify configured port and retry startup"),
            (r'File ".+", line \d+', "Trace frame, not necessarily the cause", "Inspect indicated call and test its inputs"),
            (r"\w+(Error|Exception):", "Exception at runtime", "Inspect final trace frame and reproduce with a focused test")
        ]:
            if re.search(pattern, line):
                findings.append(dict(observed=line[:240], hypothesis=hypothesis, suggestion=fix))
                break
    return findings[-10:]


def managed(project):
    from core.proactive.developer_monitor import recent_log, server_manager, analyze_development_errors
    results = []
    for service in list(server_manager.load_config().get(project, {}))[:5]:
        if re.fullmatch(r"[\w .-]+", service) and recent_log(project, service, time.time()):
            report = analyze_development_errors(project, service)
            for error in report.get("recent_errors", []):
                results.extend(diagnose(error["message"]))
    return results[-10:]

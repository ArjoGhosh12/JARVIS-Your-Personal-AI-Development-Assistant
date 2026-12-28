import re

RULES = [
    ("high", r"\b(eval|exec)\(|shell\s*=\s*True", "Security", "Avoid dynamic execution of untrusted input"),
    ("medium", r"except\s*(Exception)?\s*:", "Error handling", "Handle specific exceptions and retain context"),
    ("medium", r"\bopen\(", "Resources", "Check closure on every exit"),
    ("medium", r"thread|async |await |Lock\(", "Concurrency", "Check cancellation and synchronization"),
    ("medium", r"^\+\s*(def |class |export )", "Compatibility", "Verify callers and public signatures"),
    ("low", r".{120}", "Maintainability", "Consider splitting this line"),
    ("medium", r"\b(None|return|raise)\b", "Correctness", "Verify boundary values and return paths"),
    ("high", r"^-\s*(assert|self.assert|def test_)|skipTest|pytest.skip", "Coverage", "Check for lost assertions or skipped tests")
]


def review(diffs):
    findings = []
    for name, diff in diffs.items():
        if not diff:
            continue
        for number, line in enumerate(diff.splitlines(), 1):
            if line.startswith(("+","-")) and not line.startswith(("+++","---")):
                for severity, pattern, topic, advice in RULES:
                    if re.search(pattern, line) and (line.startswith("+") or topic == "Coverage"):
                        findings.append(dict(severity=severity, file=name, diff_line=number,
                                             topic=topic, evidence=line[:180], suggestion=advice))
                        if len(findings) >= 40:
                            return findings
        if "test" not in name.lower():
            findings.append(dict(severity="info", file=name, topic="Coverage",
                                 evidence="Source changed", suggestion="Add a regression covering changed behaviour"))
    return findings

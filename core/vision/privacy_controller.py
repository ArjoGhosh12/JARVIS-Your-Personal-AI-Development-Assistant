import json
import re
from pathlib import Path

CFG = json.loads((Path(__file__).resolve().parents[2]/"config/vision_settings.json").read_text())
MANAGERS = ("keepass","bitwarden","1password","lastpass","dashlane","keeper",
            "nordpass","proton pass","protonpass","enpass","password manager","windows security")
SECRET = re.compile(r"(?i)pass(?:word|phrase|wd)|secret|token|api[ _-]?key|authorization|bearer|private key|(?:sk-|gsk_|ghp_|AKIA)\S+|[a-z0-9_+/=-]{32,}|(?:\d[ -]?){13,19}")


SECRET = re.compile(SECRET.pattern+r"|://[^/\s]+@|https?://\S*[?#]\S+|(?:cookie|sessionid)\s*[:=]")


def clean(text):
    return "\n".join("[redacted]" if SECRET.search(line) else line
                     for line in text.splitlines())[:12000]


def authorize(exe, title="", *, secure=False, protected=False):
    privacy = CFG["privacy"]
    if secure or protected:
        raise PermissionError("Secure desktop or protected window")
    if not exe or not CFG["enabled"] or not CFG["screen_capture"]["enabled"]:
        raise PermissionError("Unknown process or capture disabled")
    if any(s.casefold() in exe.casefold() for s in privacy["blocked_applications"] if s):
        raise PermissionError("Application blocked by privacy settings")
    if any(s in exe.lower() or re.search(r"\b"+re.escape(s)+r"\b",title,re.I) for s in MANAGERS):
        raise PermissionError("Password manager or security window visible")
    if re.search(r"(?:chrome|edge|brave)://(?:password|settings/password)|about:logins", title,re.I):
        raise PermissionError("Browser credential page visible")

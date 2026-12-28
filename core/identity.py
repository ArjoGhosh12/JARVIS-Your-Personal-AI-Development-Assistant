"""Public identity only. Persistent names, auth keys and model IDs live elsewhere."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path=ROOT / "config/identity.json"):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    for key in ("name","display_name","full_name","wake_word","dashboard_title","tagline",
                "motto","user_title","greeting"):
        if not isinstance(data.get(key),str) or not data[key].strip():
            raise ValueError("Missing identity setting: "+key)
    return data


CONFIG = load()
NAME = CONFIG["name"]
DISPLAY = CONFIG["display_name"]
FULL = CONFIG["full_name"]
TITLE = CONFIG["dashboard_title"]
TAGLINE = CONFIG["tagline"]
MOTTO = CONFIG["motto"]
BRANDING = CONFIG["branding"]
ICON = ROOT / BRANDING["icon_path"]
WAKE = CONFIG["wake_word"]
ISLAND = NAME+" Dynamic Island"
ALIASES = (NAME,DISPLAY,DISPLAY.rstrip("."))
PREFIX = r"(?i)^(?:hey[\s,]+)?(?:"+"|".join(map(re.escape,ALIASES))+r")[\s,:]+"


def strip_prefix(text):
    return re.sub(PREFIX,"",text.strip(),count=1)


def introduction(text):
    if strip_prefix(text).casefold().rstrip(".!?") in {
            "who are you","what is your name","what's your name","introduce yourself",
            "what does "+NAME.lower()+" stand for"}:
        return f"I am {NAME}, the {FULL}. {TAGLINE}"


def greeting(hour):
    salutation = ("Good morning" if 5<=hour<12 else "Good afternoon" if 12<=hour<17
                  else "Good evening" if 17<=hour<21 else "Hello")
    return CONFIG["greeting"].format(salutation=salutation,title=CONFIG["user_title"],name=NAME)


def public():
    return {k:CONFIG[k] for k in ("name","display_name","full_name","dashboard_title","tagline",
                                  "motto","wake_word","theme","branding")}


def install(app):
    from fastapi.responses import FileResponse

    @app.get("/api/identity")
    def identity():
        return public()

    @app.get("/favicon.ico",include_in_schema=False)
    def icon():
        return FileResponse(ICON,media_type="image/x-icon")

    @app.get("/identity.js",include_in_schema=False)
    def script():
        return FileResponse(ROOT/"static/identity.js",media_type="text/javascript")

    @app.get("/identity.css",include_in_schema=False)
    def stylesheet():
        return FileResponse(ROOT/"static/identity.css",media_type="text/css")

import ctypes
import os
from pathlib import Path
from core.developer.discovery import EXCLUDED_DIRECTORIES

BLOCK = EXCLUDED_DIRECTORIES | set("windows programdata appdata credentials secrets passwords keys vendor target temp tmp cache caches recovery perflogs msocache private miniconda3 anaconda3 envs nuget storage localsettings libraries".split()) | {
    "program files", "program files (x86)", "system volume information", "documents and settings",
    "credentials", "password manager", "credential manager", "virtualenvs", "gradle-cache", "npm-cache",
    "application data", "windowsapps", "windows.old", "local settings", "all users", "default", "public"}


BLOCK -= {"data","dataset","datasets","models","weights","checkpoints","libraries","public","storage","rodinia","tmp"}
BLOCK.update({"browser","cookies","wallets","keychains","mozilla","google chrome","bower_components","__pypackages__","coverage","obj","out","packages-cache","steamapps"})


def config():
    import json
    return json.loads((Path(__file__).resolve().parents[2]/"config/filesystem_settings.json").read_text(encoding="utf8"))


def fixed(path):
    return os.name != "nt" or (len(path.drive) == 2 and
        ctypes.windll.kernel32.GetDriveTypeW(path.anchor) in TYPES)


def plain(path):
    info = path.lstat()
    return not (info.st_mode & 0o170000 == 0o120000 or
                getattr(info, "st_file_attributes", 0) & (1024 | 4096))


def allowed(path, exclusions):
    if not path.is_absolute() or ".." in path.parts or not fixed(path):
        return False
    for p in (*reversed(path.parents), path):
        name = p.name.casefold()
        if (name.startswith("$") or name.startswith(".") or name in BLOCK or name in exclusions
                or str(p).casefold() in exclusions or not plain(p)):
            return False
        if name and ((p / "pyvenv.cfg").exists() or (p / "conda-meta").is_dir()):
            return False
    return True



def types(options):
    return {n for n,k in [(3,"fixed"),(2,"removable"),(4,"network")] if options["include_"+k+"_drives"]}


TYPES = types(config()["drive_discovery"])


def locations(cfg, registered):
    roots = [Path(p).expanduser() for p in cfg.get("additional_directories", [])]
    if os.name == "nt" and cfg["discover_fixed_drives"]:
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        roots.extend(Path(chr(65+i)+":/") for i in range(26) if mask & (1<<i))
    elif cfg.get("standard_locations",True):
        roots.append(Path.home())
    result = []
    for root in sorted(set(roots), key=lambda p:len(p.parts)):
        if root.is_absolute() and fixed(root) and not any(root.is_relative_to(r) for r in result):
            result.append(root)
    return result

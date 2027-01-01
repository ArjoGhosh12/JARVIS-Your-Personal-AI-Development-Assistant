from core import identity as brand
import ctypes as c
from ctypes import wintypes
from pathlib import Path
from .monitor_manager import monitors, rect, physical, overlaps
import time
import threading
from .privacy_controller import authorize, clean, CFG
from .capture_diagnostics import stage, VisionError
import re

_recent = threading.local()


def owned_script(proc):
    if proc.name().casefold() not in ("python.exe", "pythonw.exe"):
        return None
    # Only the script argument establishes ownership. A file opened in an
    # editor or a project path passed to another script does not.
    args = proc.cmdline()[1:]
    while args and args[0] in ("-u", "-B", "-E", "-s", "-I"):
        args = args[1:]
    if not args or args[0].startswith("-"):
        return None
    path = Path(args[0])
    if not path.is_absolute():
        path = Path(proc.cwd()) / path
    root = Path(__file__).resolve().parents[2]
    path = path.resolve()
    if path in {root / name for name in ("launcher.py", "orion.py", "main.py",
                                          "dynamic_island.py", "floating_orion.py",
                                          "desktop/dynamic_island_widget.py")}:
        return path.name.casefold()
    return None


def island(hwnd):
    import win32process, psutil
    if not hwnd:
        return False
    pid = win32process.GetWindowThreadProcessId(hwnd)[1]
    return owned_script(psutil.Process(pid)) in ("dynamic_island.py", "dynamic_island_widget.py")


def dashboard(exe, title):
    if exe.casefold() not in CFG["browser_analysis"]["supported_browsers"]:
        return False
    page = re.sub(r" [-\u2014] (Google Chrome|Microsoft Edge|Mozilla Firefox|Brave|Zen Browser)$",
                  "", title, flags=re.I).casefold()
    return page == brand.TITLE.casefold() or page in {
        (brand.NAME + sep + name).casefold() for sep in (" ", " \u00b7 ", " | ")
        for name in ("vision","engineering","memory","memory intelligence","productivity","dashboard")}


def desktop_check():
    user = c.WinDLL("user32")
    user.OpenInputDesktop.restype = c.c_void_p
    handle = c.c_void_p(user.OpenInputDesktop(0, False, 1))
    try:
        name = c.create_unicode_buffer(256)
        size = c.c_ulong()
        if not handle or not user.GetUserObjectInformationW(
                handle, 2, name, c.sizeof(name), c.byref(size)) or name.value.lower() != "default":
            raise PermissionError("Secure or inaccessible desktop")
    finally:
        if handle:
            user.CloseDesktop(handle)


def identity(hwnd):
    import win32gui as gui, win32process, psutil
    pid = win32process.GetWindowThreadProcessId(hwnd)[1]
    proc = psutil.Process(pid)
    exe = proc.name()
    title = gui.GetWindowText(hwnd)
    affinity = c.c_ulong()
    user = c.WinDLL("user32", use_last_error=True)
    if not user.GetWindowDisplayAffinity(c.c_void_p(hwnd), c.byref(affinity)):
        # Non-layered windows can return ERROR_INVALID_PARAMETER.
        if c.get_last_error() != 87:
            raise PermissionError("Inaccessible window") from c.WinError(c.get_last_error())
    with stage("CAPTURE_AUTHORIZATION"):
        authorize(exe, title, protected=bool(affinity.value))
        if owned_script(proc) or dashboard(exe, title):
            raise PermissionError("Focus the intended application")
    return pid, exe


def editor_project(exe, title, roots, hits):
    parts = re.split(r" [-—] ",title)
    workspace_only = (len(parts) == 2 and exe.lower() == "code.exe"
                      and parts[-1].casefold() == "visual studio code")
    if len(parts)>=3 or workspace_only:
        workspace = parts[-2].casefold()
        hits = [k for k,path in roots.items() if workspace in
                (k.casefold(),path.name.casefold(),str(path).casefold())]
    return hits


def active():
    import win32gui as gui, win32api, psutil
    with physical():
        desktop_check()
        hwnd = gui.GetForegroundWindow()
        foreground = hwnd
        overlay = hwnd and island(hwnd)
        if overlay:
            stamp, previous = getattr(_recent,"target",(0,None))
            if not previous or time.monotonic()-stamp > 8:
                raise PermissionError("Select the intended application first")
            hwnd = previous["hwnd"]
        else:
            _recent.target = (0,None)
        if not hwnd or not gui.IsWindow(hwnd) or gui.IsIconic(hwnd) or not gui.IsWindowVisible(hwnd):
            raise PermissionError("No visible foreground window")
        pid, exe = identity(hwnd)
        if not pid or not exe:
            raise PermissionError("Foreground application could not be identified")
        groups = {"editor":("code.exe","devenv.exe","idea64.exe","pycharm64.exe"),
                  "terminal":("windowsterminal.exe","cmd.exe","powershell.exe","pwsh.exe"),
                  "browser":CFG["browser_analysis"]["supported_browsers"],
                  "explorer":("explorer.exe",),
                  "document":("acrord32.exe","winword.exe","powerpnt.exe","excel.exe")}
        category = next((k for k,v in groups.items() if exe.lower() in v), "other")
        project = None
        if category in ("editor","terminal"):
            from core.project_manager import load_projects, get_project_path
            try:
                cwd = Path(psutil.Process(pid).cwd()).resolve()
                roots = {}
                for key,entry in load_projects(automatic=True).items():
                    try:
                        roots[key] = get_project_path(entry)
                    except (OSError,KeyError,ValueError):
                        continue
                hits = [k for k,path in roots.items() if cwd==path]
                if category=="editor":
                    hits = editor_project(exe, gui.GetWindowText(hwnd), roots, hits)
                if len(hits)==1:
                    project = hits[0]
            except Exception:
                pass
        frame = wintypes.RECT()
        status = c.windll.dwmapi.DwmGetWindowAttribute(c.c_void_p(hwnd),9,c.byref(frame),c.sizeof(frame))
        if status:
            exc = VisionError("Windows could not determine visible window bounds.")
            exc.hresult = status
            raise exc
        if frame.right<=frame.left or frame.bottom<=frame.top:
            raise PermissionError("Invalid window bounds")
        snapshot = dict(hwnd=hwnd,pid=pid,exe=exe,category=category,project=project,
                    created=psutil.Process(pid).create_time(),title=clean(gui.GetWindowText(hwnd))[:200],
                    bounds=rect((frame.left,frame.top,frame.right,frame.bottom)),monitors=monitors(),
                    monitor=win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd,2))["Device"])
        if gui.GetForegroundWindow() != foreground:
            raise PermissionError("Focus changed during window detection")
        if overlay and snapshot != previous:
            raise PermissionError("Previous window changed. Select it again")
        if not overlay:
            _recent.target = time.monotonic(),snapshot
        return snapshot


def guard(box, target, indicator):
    import win32gui as gui
    desktop_check()
    hwnd = gui.GetTopWindow(0)
    masks = []
    for _ in range(512):
        if not hwnd:
            if target:
                raise PermissionError("Target disappeared")
            return masks
        if (hwnd != indicator and gui.IsWindowVisible(hwnd) and not gui.IsIconic(hwnd)
                and overlaps(box, rect(gui.GetWindowRect(hwnd)))
                and gui.GetClassName(hwnd) not in ("Progman","WorkerW","Shell_TrayWnd")):
            cloaked = c.c_ulong()
            c.windll.dwmapi.DwmGetWindowAttribute(c.c_void_p(hwnd),14,c.byref(cloaked),4)
            if not cloaked.value:
                if (target and hwnd != target and island(gui.GetForegroundWindow())
                        and not island(hwnd) and not gui.GetWindowLong(hwnd, -20) & 0x80):
                    raise PermissionError("Another window is above the previous target. Select the intended app")
                if island(hwnd) and hwnd!=target:
                    masks.append(gui.GetWindowRect(hwnd))
                else:
                    identity(hwnd)
                    if target and hwnd!=target:
                        masks.append(gui.GetWindowRect(hwnd))
                    elif not target:
                        from .ui_inspector import inspect
                        inspect(hwnd, foreground=False)
        if hwnd == target:
            return masks
        hwnd = gui.GetWindow(hwnd,2)
    raise PermissionError("Window enumeration incomplete")

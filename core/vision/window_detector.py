import ctypes as c
from ctypes import wintypes
from pathlib import Path
from .monitor_manager import monitors, rect, physical, overlaps
import time
import threading
from .privacy_controller import authorize, clean, CFG

_recent = threading.local()


def island(hwnd):
    import win32gui as gui, win32process, psutil
    if gui.GetWindowText(hwnd) != "JARVIS Dynamic Island":
        return False
    proc = psutil.Process(win32process.GetWindowThreadProcessId(hwnd)[1])
    return any(Path(arg).name.lower() in ("dynamic_island.py","dynamic_island_widget.py")
               and (Path(proc.cwd())/arg).resolve().is_relative_to(Path(__file__).resolve().parents[2])
               for arg in proc.cmdline())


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
            raise PermissionError("Inaccessible window")
    authorize(exe, title, protected=bool(affinity.value))
    if title.lower().startswith(("j.a.r.v.i.s.","jarvis vision","jarvis dashboard","jarvis dynamic island",
                                 "jarvis engineering","jarvis productivity","jarvis memory")) or (
            exe.lower().startswith("python") and
            any(Path(arg).name.lower() in ("launcher.py","jarvis.py","main.py","dynamic_island.py","dynamic_island_widget.py")
                and (Path(proc.cwd())/arg).resolve().is_relative_to(Path(__file__).resolve().parents[2])
                for arg in proc.cmdline())):
        raise PermissionError("Focus the intended application")
    return pid, exe


def active():
    import win32gui as gui, win32api, psutil
    with physical():
        desktop_check()
        hwnd = gui.GetForegroundWindow()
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
                for key,entry in load_projects().items():
                    try:
                        roots[key] = get_project_path(entry)
                    except (OSError,KeyError,ValueError):
                        continue
                hits = [k for k,path in roots.items() if cwd==path]
                if category=="editor":
                    import re
                    parts = re.split(r" [-—] ",gui.GetWindowText(hwnd))
                    if len(parts)>=3:
                        workspace = parts[-2].casefold()
                        hits = [k for k,path in roots.items() if workspace in
                                (k.casefold(),path.name.casefold(),str(path).casefold())]
                if len(hits)==1:
                    project = hits[0]
            except Exception:
                pass
        frame = wintypes.RECT()
        if c.windll.dwmapi.DwmGetWindowAttribute(c.c_void_p(hwnd),9,c.byref(frame),c.sizeof(frame)):
            raise PermissionError("Visible bounds unavailable")
        if frame.right<=frame.left or frame.bottom<=frame.top:
            raise PermissionError("Invalid window bounds")
        snapshot = dict(hwnd=hwnd,pid=pid,exe=exe,category=category,project=project,
                    created=psutil.Process(pid).create_time(),title=clean(gui.GetWindowText(hwnd))[:200],
                    bounds=rect((frame.left,frame.top,frame.right,frame.bottom)),monitors=monitors(),
                    monitor=win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd,2))["Device"])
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

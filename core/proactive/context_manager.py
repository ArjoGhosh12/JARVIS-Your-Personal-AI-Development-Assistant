import psutil


def foreground(projects, cfg):
    result = {"application": "unknown", "project": "unknown"}
    if not cfg["enabled"]:
        return result
    try:
        import win32gui
        import win32process
        hwnd = win32gui.GetForegroundWindow()
        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
        proc = psutil.Process(pid)
        if cfg["detect_active_application"]:
            result["application"] = proc.name()
        if cfg["detect_active_project"] and proc.name().lower() in {
                "code.exe","pycharm64.exe","devenv.exe","python.exe","node.exe","powershell.exe","pwsh.exe","cmd.exe"}:
            from pathlib import Path
            cwd = Path(proc.cwd()).resolve()
            matches = [name for name,path in projects.items() if cwd.is_relative_to(path)]
            if len(matches) == 1:
                result["project"] = matches[0]
    except Exception:
        pass
    return result

"""Isolate blocking COM calls in a disposable, read-only process."""
import json
import subprocess
import sys
from pathlib import Path
from .privacy_controller import CFG, clean, authorize


def traverse(root, limit, depth):
    queue = [(root,0)]
    result = []
    for _ in range(min(limit,200)):
        if not queue:
            break
        item, level = queue.pop(0)
        try:
            if item.CurrentIsOffscreen:
                continue
            if item.CurrentIsPassword:
                raise PermissionError("Password control")
            from pywinauto.uia_defines import IUIA
            api = IUIA()
            kind = api.known_control_type_ids.get(item.CurrentControlType, "Unknown")
            name = "" if level==0 else clean(item.CurrentName or "")[:180]
            if kind=="Edit" and name.lower() in ("address and search bar","search or enter address",
                                                  "address bar","address","search with google or enter address"):
                # Read only a visible browser/navigation address control, never form values.
                try:
                    value = item.GetCurrentPropertyValue(30045)
                    if isinstance(value,str) and value.startswith(("https://","http://","chrome://",
                                                                 "edge://","brave://","about:")):
                        authorize("browser",value)
                        if "@" not in value:
                            name = clean(value.split("?")[0].split("#")[0])[:180]
                except PermissionError:
                    raise
                except Exception:
                    pass
            entry = dict(type=kind,name=name,enabled=bool(item.CurrentIsEnabled),depth=level)
            if kind in ("TabItem","ListItem","DataItem","TreeItem"):
                try:
                    entry["selected"] = bool(item.GetCurrentPropertyValue(30079))
                except Exception:
                    pass
            result.append(entry)
            if level<min(depth,8):
                walker = api.iuia.ControlViewWalker
                child = walker.GetFirstChildElement(item)
                for i in range(limit-len(queue)-len(result)):
                    if not child:
                        break
                    queue.append((child,level+1))
                    child = walker.GetNextSiblingElement(child)
        except PermissionError:
            raise
        except Exception:
            continue
    return result


def inspect(hwnd, foreground=True):
    if not CFG["ui_inspection"]["enabled"]:
        raise PermissionError("Enable accessibility checks to exclude sensitive inputs")
    result = subprocess.run([sys.executable,"-B","-m",__name__,str(hwnd),str(int(foreground))],
                            timeout=12,capture_output=True,creationflags=0x08000000,
                            cwd=Path(__file__).resolve().parents[2])
    if result.returncode==5:
        raise PermissionError("Browser credential page visible")
    if result.returncode==3:
        raise PermissionError("Password field visible. Hide it and retry")
    if result.returncode==4:
        raise PermissionError("Focus changed. Select the intended window")
    if result.returncode == 6:
        from .capture_diagnostics import VisionError
        raise VisionError("UI Automation found no window element.")
    if result.returncode:
        # Only accept the numeric code and exception class from the isolated worker.
        import re
        from .capture_diagnostics import VisionError
        match = re.search(rb"UIA_FAILURE ([A-Za-z_]\w{0,63}) (-?\d+)\s*$", result.stderr)
        if match:
            error = VisionError("Windows accessibility inspection failed.")
            error.worker_exception = match[1].decode("ascii")
            error.returncode = result.returncode
            if int(match[2]):
                error.hresult = int(match[2])
            raise error
        result.check_returncode()
    return json.loads(result.stdout)


if __name__=="__main__":
    def worker_error(kind, exc, traceback):
        code = getattr(exc, "hresult", None) or getattr(exc, "winerror", None) or 0
        print("UIA_FAILURE", kind.__name__, int(code), file=sys.stderr)
    sys.excepthook = worker_error
    from pywinauto.uia_defines import IUIA
    import win32gui
    handle = int(sys.argv[1])
    if sys.argv[2]=="1" and handle != win32gui.GetForegroundWindow():
        from .window_detector import island
        if not island(win32gui.GetForegroundWindow()):
            sys.exit(4)
    cfg = CFG["ui_inspection"]
    try:
        api = IUIA().iuia
        root = api.ElementFromHandle(handle)
        if not root:
            sys.exit(6)
        if root.CurrentIsPassword:
            sys.exit(3)
        # The bounded summary traversal may never reach deeply nested browser inputs.
        sensitive = api.CreateAndCondition(api.CreatePropertyCondition(30019,True),
                                           api.CreatePropertyCondition(30022,False))
        if root.FindFirst(4,sensitive):
            sys.exit(3)
        print(json.dumps(traverse(root,
                                  min(200,cfg["maximum_elements"]),cfg["maximum_depth"])))
    except PermissionError as exc:
        sys.exit(3 if str(exc)=="Password control" else 5)

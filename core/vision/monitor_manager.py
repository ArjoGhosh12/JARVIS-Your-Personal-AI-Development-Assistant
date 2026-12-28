"""All rectangles are physical virtual-desktop x, y, width, height."""
from contextlib import contextmanager
import ctypes as c


@contextmanager
def physical():
    api = c.WinDLL("user32", use_last_error=True)
    api.SetThreadDpiAwarenessContext.restype = c.c_void_p
    old = api.SetThreadDpiAwarenessContext(c.c_void_p(-4))
    if not old:
        raise OSError("DPI context unavailable") from c.WinError(c.get_last_error())
    try:
        yield
    finally:
        api.SetThreadDpiAwarenessContext(c.c_void_p(old))


def rect(edges):
    x, y, right, bottom = edges
    return x, y, right-x, bottom-y


def monitors():
    import win32api
    rows = []
    for handle, _, _ in win32api.EnumDisplayMonitors():
        info = win32api.GetMonitorInfo(handle)
        rows.append(dict(device=info["Device"], bounds=rect(info["Monitor"]),
                         primary=bool(info["Flags"] & 1)))
    return sorted(rows, key=lambda r: not r["primary"])


def overlaps(a, b):
    x, y, w, h = a
    u, v, i, j = b
    return x < u+i and u < x+w and y < v+j and v < y+h


def bounds(mode, window, index=0, region=None):
    screens = [m["bounds"] for m in window["monitors"]]
    if not screens:
        raise ValueError("No monitor bounds available")
    if mode == "active_window" and window.get("monitor") and not any(
            m.get("device") == window["monitor"] and overlaps(window["bounds"], m["bounds"])
            for m in window["monitors"]):
        raise PermissionError("Window is no longer on its selected monitor")
    x, y = min(m[0] for m in screens), min(m[1] for m in screens)
    right = max(m[0]+m[2] for m in screens)
    bottom = max(m[1]+m[3] for m in screens)
    if mode == "desktop":
        box = rect((x, y, right, bottom))
    elif mode == "region":
        box = region
    elif mode == "active_window":
        a,b,w,h = window["bounds"]
        box = rect((max(a,x), max(b,y), min(a+w,right), min(b+h,bottom)))
    elif mode in ("primary","monitor"):
        box = screens[0 if mode == "primary" else index]
    else:
        raise ValueError("Unknown scope")
    a,b,w,h = box
    if not (x <= a < a+w <= right and y <= b < b+h <= bottom and
            w*h <= 24000000 and any(overlaps(box,m) for m in screens)):
        raise ValueError("Invalid or oversized rectangle")
    return tuple(box)

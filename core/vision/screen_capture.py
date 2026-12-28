from core import identity as brand
import time
from .monitor_manager import physical, bounds
from .window_detector import active, guard
from .capture_diagnostics import VisionError, stage


def capture(window, mode="active_window", index=0, region=None, cancel=None):
    import mss, win32gui as gui
    from PIL import Image, ImageDraw
    with physical():
        with stage("TARGET_WINDOW_VALIDATION"):
            box = bounds(mode, window, index, region)
        x,y,w,h = box
        primary = next((m["bounds"] for m in window["monitors"]
                        if m.get("device") and m["device"] == window.get("monitor")),
                       window["monitors"][0]["bounds"])
        badge = gui.CreateWindowEx(0x08000088, "STATIC", f"  {brand.NAME}  •  CAPTURING SCREEN",
                                   0x80000000, primary[0],primary[1],260,26,0,0,0,None)
        try:
            gui.ShowWindow(badge, 4)
            gui.UpdateWindow(badge)
            time.sleep(.75)
            if not gui.IsWindowVisible(badge):
                raise PermissionError("Indicator unavailable")
            try:
                session = mss.mss()
            except Exception as exc:
                raise VisionError("MSS initialization failed.") from exc
            with session as camera:
                target = window["hwnd"] if mode=="active_window" else None
                masks = guard(box,target,badge)
                if active()!=window:
                    raise PermissionError("Target changed")
                gui.ShowWindow(badge, 0)
                import ctypes
                ctypes.windll.dwmapi.DwmFlush()
                if cancel and cancel.is_set():
                    raise InterruptedError()
                try:
                    shot = camera.grab((x,y,x+w,y+h))
                except Exception as exc:
                    raise VisionError("MSS could not capture the selected bounds.") from exc
                masks += guard(box,target,badge)
                if active()!=window:
                    raise PermissionError("Target changed")
            image = Image.frombytes("RGB",shot.size,shot.bgra,"raw","BGRX")
            if all(lo==hi for lo,hi in image.getextrema()):
                raise PermissionError("Blank or protected frame")
            for a,b,r,d in masks:
                ImageDraw.Draw(image).rectangle((a-x,b-y,r-x,d-y),fill="black")
            if all(lo==hi for lo,hi in image.getextrema()):
                raise PermissionError("Blank or protected frame")
            return image
        finally:
            gui.DestroyWindow(badge)

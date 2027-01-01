import ctypes as c
import os
import time
from pathlib import Path
import psutil


def foreground(roots):
    if os.name != "nt":
        return None
    from core.vision.window_detector import editor_project
    u = c.WinDLL("user32")
    last = (c.c_uint32 * 2)(8,0)
    if not u.GetLastInputInfo(last):
        return None
    idle = ((c.windll.kernel32.GetTickCount()-last[1]) & 0xffffffff)/1000
    u.GetForegroundWindow.restype = c.c_void_p
    hwnd = c.c_void_p(u.GetForegroundWindow())
    pid = c.c_uint32()
    if not u.GetWindowThreadProcessId(hwnd,c.byref(pid)):
        return None
    proc = psutil.Process(pid.value)
    exe = proc.name().lower()
    if exe not in {"code.exe","devenv.exe","idea64.exe","pycharm64.exe","cursor.exe"}:
        return None
    buf = c.create_unicode_buffer(512)
    if not u.GetWindowTextW(hwnd,buf,512) or u.GetForegroundWindow()!=hwnd.value:
        return None
    hits = editor_project(exe,buf.value,roots,[])
    if len(hits)==1:
        return hits[0],exe[:-4],idle


class Activity:
    current = None

    def record_edit(self,project):
        # At most one corroborated edit per active session. Avoid storing filenames.
        with self.lock,self.db:
            if not self.current or self.current[0]!=project or time.time()-self.current[3]>45:
                return
            self.db.execute("""UPDATE sessions SET info=json_set(info,'$.source_edit',1)
                            WHERE id=? AND seconds>0 AND json_extract(info,'$.source_edit') IS NULL""",
                            (self.current[2],))

    def sample(self):
        cfg = self.cfg["activity_tracking"]
        if not all(cfg[k] for k in ("enabled","track_active_application","track_active_project","track_development_sessions")) or self.paused:
            self.current = None
            return
        roots = {r["id"]:Path(r["path"]) for r in self.projects() if not r["missing"]}
        try:
            sample = foreground(roots)
        except (ImportError,OSError,psutil.Error):
            sample = None
        self.observe(sample,time.time())

    def observe(self, sample, now):
        cfg = self.cfg["activity_tracking"]
        prev = self.current
        self.current = None
        if self.paused or not sample or sample[2] >= cfg["idle_threshold_seconds"]:
            return
        pid,editor,idle = sample
        if prev and (not 0 < now-prev[3] <= cfg["sample_interval_seconds"]*2
                     or time.localtime(now)[:3] != time.localtime(prev[3])[:3]):
            prev = None
        if prev and prev[:2] == (pid,editor):
            # Only credit intervals with fresh input. Repeated passive samples add nothing.
            delta = max(0,now-idle-prev[3])
            self.db.execute("UPDATE sessions SET end=?,seconds=seconds+? WHERE id=?", (now,delta,prev[2]))
            sid = prev[2]
        else:
            row = self.db.execute("SELECT info FROM projects WHERE id=? AND active",(pid,)).fetchone()
            if not row:
                return
            sid = self.db.execute("INSERT INTO sessions(project,editor,start,end,seconds,info,switched) VALUES(?,?,?,?,0,?,?)",
                                  (pid,editor,now,now,row[0],prev[0] if prev and prev[0]!=pid else None)).lastrowid
        self.current = pid,editor,sid,now

    def prune(self, now):
        cutoff = now-86400*self.days
        self.db.execute("DELETE FROM sessions WHERE end<?",(cutoff,))
        self.db.execute("DELETE FROM events WHERE at<?",(cutoff,))
        self.db.execute("DELETE FROM solutions WHERE at<?",(cutoff,))


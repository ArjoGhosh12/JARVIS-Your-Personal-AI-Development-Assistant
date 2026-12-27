from itertools import islice
from pathlib import Path
import psutil
from hud.state import hud_state


def sample():
    try:
        data = hud_state.telemetry()
        return {k: data[k] for k in ("cpu","ram","disk","battery","charging")}
    except Exception:
        data = {}
        for key, read in (("cpu", psutil.cpu_percent), ("ram", lambda: psutil.virtual_memory().percent),
                          ("disk", lambda: psutil.disk_usage(Path.home().anchor).percent),
                          ("battery", lambda: psutil.sensors_battery())):
            try:
                value = read()
                if key == "battery" and value is not None:
                    data["charging"] = value.power_plugged
                    value = value.percent
                data[key] = value
            except Exception:
                data[key] = None
        return data


class System:
    def __init__(self):
        self.since = {}
        self.high = set()
        self.previous = None

    def inspect(self, data, cfg, now, interval):
        if self.previous is not None and not 0 <= now-self.previous <= 3*interval:
            self.since.clear()
            self.high.clear()
        self.previous = now
        findings = []
        for key in ("cpu","ram","disk","battery"):
            value = data.get(key)
            limit = cfg[key+"_warning_percent"]
            low = key == "battery"
            margin = 5 if key in self.high else 0
            if (value is None or (low and data.get("charging") is not False)
                    or (value > limit+margin if low else value < limit-margin)):
                self.since.pop(key, None)
                self.high.discard(key)
                continue
            elapsed = now-self.since.setdefault(key, now)
            if elapsed >= cfg["sustained_warning_seconds"]:
                self.high.add(key)
                evidence = dict(percent=value, threshold=limit, seconds=int(elapsed))
                if key in ("cpu","ram"):
                    evidence["processes"] = self.processes(key)
                findings.append((key,key,evidence))
        return findings

    @staticmethod
    def processes(key):
        found = []
        try:
            for proc in islice(psutil.process_iter(), 96):
                try:
                    if proc.pid:
                        value = proc.cpu_percent() if key == "cpu" else proc.memory_percent()
                        if value > 0:
                            found.append((round(value,2),proc.name()))
                except (OSError,psutil.Error):
                    continue
        except (OSError,psutil.Error):
            pass
        return [dict(name=name,percent=value) for value,name in sorted(found,reverse=True)[:3]]

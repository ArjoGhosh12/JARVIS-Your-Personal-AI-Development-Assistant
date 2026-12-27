# Confidence is a ranking heuristic, never a probability.
# 1 = recorded deadline/exit, .9 = sustained measurement or tracked diff,
# .8 = indirect signal (port probe or keyword match).
RULES = {
    "cpu": ("Sustained high CPU usage", "Review busy processes.", "high", .9),
    "ram": ("Sustained high memory usage", "Review memory-heavy applications.", "high", .9),
    "disk": ("System drive nearly full", "Review storage usage.", "high", .9),
    "battery": ("Low battery on battery power", "Connect the charger.", "high", .9),
    "server": ("Managed server exited", "Inspect the server log.", "high", 1),
    "service": ("Configured port unavailable", "Check the local service configuration.", "normal", .8),
    "errors": ("Repeated error indicators in recent logs", "Review recent development errors.", "normal", .8),
    "git": ("Tracked project changes pending", "Review the working tree and staging area.", "normal", .9),
    "deadline": ("Task deadline approaching", "Review the remaining work.", "high", 1),
    "overdue": ("Task overdue", "Review the missed deadline.", "urgent", 1),
    "urgent": ("Urgent task pending", "Review this task next.", "high", 1)
}

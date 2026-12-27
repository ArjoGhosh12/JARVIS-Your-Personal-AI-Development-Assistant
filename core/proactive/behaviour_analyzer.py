from datetime import datetime, timedelta


def aggregate(db, cfg, context, now):
    day = datetime.fromtimestamp(now).date()
    with db.transaction(True) as c:
        c.execute("DELETE FROM usage WHERE day<=?", ((day-timedelta(days=cfg["retention_days"])).isoformat(),))
        if cfg["enabled"] and cfg["store_application_usage"]:
            for kind, name in context.items():
                if name != "unknown":
                    c.execute("""INSERT INTO usage VALUES(?,?,?,1)
                        ON CONFLICT(day,kind,name) DO UPDATE SET samples=samples+1""",
                        (day.isoformat(),kind,name))

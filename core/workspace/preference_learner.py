def correct(db,kind,value,replacement):
    # Suppression survives recomputation from sessions. Never write into explicit memory.
    db.execute("INSERT OR REPLACE INTO preferences VALUES(?,?,'dismissed')",(kind,value))
    if replacement:
        db.execute("DELETE FROM preferences WHERE kind=? AND state='explicit'",(kind,))
        db.execute("INSERT OR REPLACE INTO preferences VALUES(?,?,'explicit')",(kind,replacement))


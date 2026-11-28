"""Full refresh of security.group_member from an Entra ID membership export.

In production the export comes from Microsoft Graph (GET /groups/{id}/transitiveMembers) on a schedule.
The refresh runs in one transaction, so report users never see a half-synced table.
"""
import json
import sys

from .db import connect


def sync(con, groups):
    cur = con.cursor()
    cur.execute("SELECT group_name, user_principal FROM security.group_member")
    before = set(cur.fetchall())
    after = {(g, u) for g, members in groups.items() for u in members}
    cur.execute("BEGIN TRANSACTION")
    try:
        cur.execute("DELETE FROM security.group_member")
        cur.executemany("INSERT INTO security.group_member (group_name, user_principal) VALUES (%s, %s)",
                        sorted(after))
        cur.execute("COMMIT TRANSACTION")
    except Exception:
        cur.execute("ROLLBACK TRANSACTION")
        raise
    return len(after - before), len(before - after)


if __name__ == "__main__":
    added, removed = sync(connect("rls_demo"), json.load(open(sys.argv[1])))
    print(f"memberships added: {added}, removed: {removed}")

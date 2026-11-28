"""Create the demo database: tables, RLS policy, permissions, data, and one database user per person.

Users are created WITHOUT LOGIN so tests can impersonate them with EXECUTE AS USER. USER_NAME() then
returns the UPN, which is what Fabric Warehouse returns for an Entra user.
"""
from . import data
from .db import connect, run_sql_file, wait_for_server
from .sync_groups import sync

DB = "rls_demo"


def setup():
    wait_for_server()
    master = connect()
    master.cursor().execute(f"IF DB_ID('{DB}') IS NOT NULL BEGIN ALTER DATABASE {DB} SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE {DB}; END")
    master.cursor().execute(f"CREATE DATABASE {DB}")
    con = connect(DB)
    for f in ["sql/01_tables.sql", "sql/02_row_level_security.sql", "sql/03_permissions.sql"]:
        run_sql_file(con, f)

    cur = con.cursor()
    cur.executemany("INSERT INTO sales.orders VALUES (%s, %s, %s, %s, %s)", data.orders())
    cur.executemany("INSERT INTO security.group_scope VALUES (%s, %s, %s)",
                    [(g, c, r) for g, scopes in data.GROUP_SCOPES.items() for c, r in scopes])
    sync(con, data.membership())

    for u in data.users() + [f"etl-service@{data.DOMAIN}"]:
        cur.execute(f"CREATE USER [{u}] WITHOUT LOGIN")
        cur.execute(f"ALTER ROLE report_reader ADD MEMBER [{u}]")
    return con


if __name__ == "__main__":
    setup()
    print(f"database {DB} ready")

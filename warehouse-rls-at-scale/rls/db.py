import os
import re
import time
from pathlib import Path

import pymssql


def connect(database="master"):
    return pymssql.connect(server=os.getenv("MSSQL_HOST", "localhost"), port=os.getenv("MSSQL_PORT", "1433"),
                           user=os.getenv("MSSQL_USER", "sa"), password=os.environ["MSSQL_SA_PASSWORD"],
                           database=database, autocommit=True)


def wait_for_server(timeout=120):
    deadline = time.time() + timeout
    while True:
        try:
            connect().close()
            return
        except Exception:
            if time.time() > deadline:
                raise
            time.sleep(3)


def run_sql_file(con, path):
    """Execute a script split on GO lines, like sqlcmd does."""
    cur = con.cursor()
    for batch in re.split(r"^\s*GO\s*$", Path(path).read_text(), flags=re.M | re.I):
        if batch.strip():
            cur.execute(batch)

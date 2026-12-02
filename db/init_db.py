"""Load schema.sql into MySQL using the login in .env."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pymysql

import config


def main():
    sql = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
    sql = re.sub(r"^\s*--.*$", "", sql, flags=re.M)
    sql = sql.replace("fitness", config.MYSQL_DATABASE)
    try:
        conn = pymysql.connect(**config.MYSQL, charset="utf8mb4", autocommit=True)
    except pymysql.err.OperationalError as e:
        sys.exit(f"Could not log in to MySQL. Check MYSQL_USER and MYSQL_PASSWORD in .env. ({e.args[0]})")
    with conn, conn.cursor() as cur:
        for statement in filter(str.strip, sql.split(";")):
            cur.execute(statement)
        cur.execute("SHOW TABLES")
        print("Database ready. Tables:", ", ".join(r[0] for r in cur.fetchall()))


if __name__ == "__main__":
    main()

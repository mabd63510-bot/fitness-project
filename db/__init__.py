"""Small MySQL helpers. Each call opens its own connection."""
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

import config


def connect(database=config.MYSQL_DATABASE):
    return pymysql.connect(**config.MYSQL, database=database, charset="utf8mb4",
                           cursorclass=DictCursor, autocommit=False)


@contextmanager
def transaction():
    """Yield a cursor. Commit on success, roll back on any error."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def rows(sql, args=None):
    with transaction() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def one(sql, args=None):
    with transaction() as cur:
        cur.execute(sql, args)
        return cur.fetchone()


def run(sql, args=None):
    """Run one write and return the new row id."""
    with transaction() as cur:
        cur.execute(sql, args)
        return cur.lastrowid

from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from app.config import DB_PATH


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS media (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          data_count INTEGER NOT NULL,
          spare_count INTEGER NOT NULL,
          active TEXT NOT NULL DEFAULT '否',
          frozen TEXT NOT NULL DEFAULT '否'
        );
        CREATE TABLE IF NOT EXISTS blocks (
          id INTEGER PRIMARY KEY,
          media_id INTEGER NOT NULL,
          phys_no INTEGER NOT NULL,
          kind TEXT NOT NULL,
          payload TEXT NOT NULL DEFAULT '',
          wear INTEGER NOT NULL DEFAULT 0,
          soft_hits INTEGER NOT NULL DEFAULT 0,
          UNIQUE(media_id, phys_no)
        );
        CREATE TABLE IF NOT EXISTS map_rows (
          id INTEGER PRIMARY KEY,
          media_id INTEGER NOT NULL,
          lba INTEGER NOT NULL,
          phys_no INTEGER NOT NULL,
          generation INTEGER NOT NULL,
          align TEXT NOT NULL,
          UNIQUE(media_id, lba)
        );
        CREATE TABLE IF NOT EXISTS io_log (
          id INTEGER PRIMARY KEY,
          media_id INTEGER NOT NULL,
          op TEXT NOT NULL,
          lba INTEGER NOT NULL,
          phys_no INTEGER,
          payload TEXT NOT NULL DEFAULT '',
          result TEXT NOT NULL,
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS trail_events (
          id INTEGER PRIMARY KEY,
          media_id INTEGER NOT NULL,
          kind TEXT NOT NULL,
          lba INTEGER,
          from_phys INTEGER,
          to_phys INTEGER,
          detail TEXT NOT NULL DEFAULT '',
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS erase_jobs (
          id INTEGER PRIMARY KEY,
          media_id INTEGER NOT NULL,
          phys_no INTEGER NOT NULL,
          state TEXT NOT NULL,
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS verify_proj (
          id INTEGER PRIMARY KEY,
          media_id INTEGER NOT NULL,
          kind TEXT NOT NULL,
          ref_id INTEGER,
          projection TEXT NOT NULL,
          at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS block_rules (
          id INTEGER PRIMARY KEY,
          pick TEXT NOT NULL,
          exhausted TEXT NOT NULL,
          soft_limit INTEGER NOT NULL,
          scrub TEXT NOT NULL,
          wear_limit INTEGER NOT NULL
        );
        """
    )

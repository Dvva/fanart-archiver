"""SQLite 存储层：作品、文件去重、下载历史、站点能力台账。"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .models import Work, now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS works (
    site        TEXT NOT NULL,
    work_id     TEXT NOT NULL,
    title       TEXT DEFAULT '',
    author      TEXT DEFAULT '',
    author_id   TEXT DEFAULT '',
    likes       INTEGER DEFAULT 0,
    bookmarks   INTEGER DEFAULT 0,
    views       INTEGER DEFAULT 0,
    tags        TEXT DEFAULT '[]',      -- JSON 数组
    r18         INTEGER DEFAULT 0,
    page_count  INTEGER DEFAULT 1,
    score       REAL DEFAULT 0,
    created_at  TEXT DEFAULT '',
    fetched_at  TEXT DEFAULT '',
    PRIMARY KEY (site, work_id)
);

CREATE TABLE IF NOT EXISTS files (
    site        TEXT NOT NULL,
    work_id     TEXT NOT NULL,
    path        TEXT NOT NULL,
    sha256      TEXT DEFAULT '',
    phash       TEXT DEFAULT '',
    size        INTEGER DEFAULT 0,
    downloaded_at TEXT DEFAULT '',
    PRIMARY KEY (site, work_id, path)
);
CREATE INDEX IF NOT EXISTS idx_files_sha256 ON files(sha256);

CREATE TABLE IF NOT EXISTS download_history (
    site        TEXT NOT NULL,
    work_id     TEXT NOT NULL,
    status      TEXT NOT NULL,          -- ok / failed / skipped
    error       TEXT DEFAULT '',
    updated_at  TEXT DEFAULT '',
    PRIMARY KEY (site, work_id)
);

CREATE TABLE IF NOT EXISTS site_capability (
    site        TEXT NOT NULL,
    capability  TEXT NOT NULL,
    status      TEXT NOT NULL,          -- ok / partial / no / blocked / untested
    evidence    TEXT DEFAULT '',
    blocked_by  TEXT DEFAULT '',
    tested_at   TEXT DEFAULT '',
    PRIMARY KEY (site, capability)
);
"""


class Storage:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ---------- works ----------
    def upsert_work(self, work: Work) -> None:
        row = work.as_db_row()
        row["tags"] = json.dumps(work.tags, ensure_ascii=False)
        cols = ", ".join(row)
        marks = ", ".join(f":{k}" for k in row)
        self.conn.execute(
            f"INSERT INTO works ({cols}) VALUES ({marks}) "
            "ON CONFLICT(site, work_id) DO UPDATE SET "
            + ", ".join(f"{k}=excluded.{k}" for k in row if k not in ("site", "work_id")),
            row,
        )
        self.conn.commit()

    def has_work(self, site: str, work_id: str) -> bool:
        cur = self.conn.execute(
            "SELECT 1 FROM works WHERE site=? AND work_id=?", (site, work_id)
        )
        return cur.fetchone() is not None

    def get_work(self, site: str, work_id: str) -> Work | None:
        cur = self.conn.execute(
            "SELECT * FROM works WHERE site=? AND work_id=?", (site, work_id)
        )
        row = cur.fetchone()
        if row is None:
            return None
        return Work(
            site=row["site"],
            work_id=row["work_id"],
            title=row["title"],
            author=row["author"],
            author_id=row["author_id"],
            likes=row["likes"],
            bookmarks=row["bookmarks"],
            views=row["views"],
            tags=json.loads(row["tags"] or "[]"),
            r18=bool(row["r18"]),
            page_count=row["page_count"],
            score=row["score"],
            created_at=row["created_at"],
            fetched_at=row["fetched_at"],
        )

    # ---------- files ----------
    def has_hash(self, sha256: str) -> bool:
        if not sha256:
            return False
        cur = self.conn.execute("SELECT 1 FROM files WHERE sha256=? LIMIT 1", (sha256,))
        return cur.fetchone() is not None

    def add_file(
        self,
        site: str,
        work_id: str,
        path: str,
        sha256: str = "",
        phash: str = "",
        size: int = 0,
    ) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO files (site, work_id, path, sha256, phash, size, downloaded_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (site, work_id, path, sha256, phash, size, now_iso()),
        )
        self.conn.commit()

    # ---------- history ----------
    def mark_download(self, site: str, work_id: str, status: str, error: str = "") -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO download_history (site, work_id, status, error, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (site, work_id, status, error, now_iso()),
        )
        self.conn.commit()

    def download_status(self, site: str, work_id: str) -> str:
        """返回 ok / failed / skipped / 空串（没记录）。"""
        cur = self.conn.execute(
            "SELECT status FROM download_history WHERE site=? AND work_id=?",
            (site, work_id),
        )
        row = cur.fetchone()
        return row["status"] if row else ""

    # ---------- capability ----------
    def set_capability(
        self,
        site: str,
        capability: str,
        status: str,
        evidence: str = "",
        blocked_by: str = "",
    ) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO site_capability "
            "(site, capability, status, evidence, blocked_by, tested_at) VALUES (?, ?, ?, ?, ?, ?)",
            (site, capability, status, evidence, blocked_by, now_iso()),
        )
        self.conn.commit()

    def list_capabilities(self, site: str | None = None) -> list[sqlite3.Row]:
        if site:
            cur = self.conn.execute(
                "SELECT * FROM site_capability WHERE site=? ORDER BY capability", (site,)
            )
        else:
            cur = self.conn.execute("SELECT * FROM site_capability ORDER BY site, capability")
        return list(cur.fetchall())

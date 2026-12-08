"""作品与文件的基础数据模型。"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone


def now_iso() -> str:
    """当前 UTC 时间，统一入库格式。"""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(slots=True)
class Work:
    """一个作品（一张图或多页作品）。site + work_id 是全局唯一键。"""

    site: str
    work_id: str
    title: str = ""
    author: str = ""
    author_id: str = ""
    likes: int = 0
    bookmarks: int = 0
    views: int = 0
    tags: list[str] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)
    r18: bool = False
    page_count: int = 1
    score: float = 0.0
    created_at: str = ""
    fetched_at: str = field(default_factory=now_iso)
    raw: dict = field(default_factory=dict, repr=False)

    @property
    def key(self) -> str:
        return f"{self.site}:{self.work_id}"

    @property
    def weighted_score(self) -> float:
        return self.score

    def as_db_row(self) -> dict:
        """转成 works 表的列。tags/raw 以 JSON 存。"""
        row = asdict(self)
        row.pop("urls", None)  # urls 只在内存里用，不入 works 表
        row.pop("raw", None)
        return row


@dataclass(slots=True)
class DownloadedFile:
    """一次落盘记录，用于内容哈希去重与历史。"""

    site: str
    work_id: str
    path: str
    sha256: str = ""
    phash: str = ""
    size: int = 0
    downloaded_at: str = field(default_factory=now_iso)

"""下载器：限速、重试、安全命名、按站点/分级落盘。"""

from __future__ import annotations

import re
import time
from pathlib import Path

import requests

from .config import Config
from .storage import Storage

_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(text: str, limit: int = 80) -> str:
    """把标题/作者名清洗成 Windows 可用文件名，并截断。"""
    cleaned = _ILLEGAL.sub("_", text).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        cleaned = "untitled"
    return cleaned[:limit].rstrip(" .")


class RateLimiter:
    """最简限速：相邻两次请求至少间隔 1/rate 秒。"""

    def __init__(self, rate: float):
        self.interval = 1.0 / rate if rate > 0 else 0.0
        self._last = 0.0

    def wait(self) -> None:
        if self.interval <= 0:
            return
        gap = time.monotonic() - self._last
        if gap < self.interval:
            time.sleep(self.interval - gap)
        self._last = time.monotonic()


class Downloader:
    def __init__(self, config: Config, storage: Storage):
        self.config = config
        self.storage = storage
        self.session = requests.Session()
        proxies = {"http": config.general.proxy, "https": config.general.proxy} if config.general.proxy else None
        if proxies:
            self.session.proxies.update(proxies)
        self.session.headers["User-Agent"] = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) fanart-archiver/0.1"
        )

    def dest_dir(self, site: str, r18: bool, author: str, work_title: str) -> Path:
        """下载目录规则：<根>/<站点>/<R18 或 normal>/<作者>/<作品>/。"""
        root = Path(self.config.general.download_root)
        rating = "R18" if r18 else "normal"
        return root / site / rating / safe_name(author or "unknown") / safe_name(work_title or "untitled")

    def download(
        self,
        url: str,
        dest_dir: Path,
        filename: str,
        referer: str = "",
        limiter: RateLimiter | None = None,
    ) -> Path:
        """下载单文件，返回落盘路径。失败抛 requests 异常，由调用方记录。"""
        dest_dir.mkdir(parents=True, exist_ok=True)
        target = dest_dir / safe_name(filename, limit=120)
        headers = {"Referer": referer} if referer else None
        last_exc: Exception | None = None
        for attempt in range(1, self.config.general.retries + 1):
            if limiter:
                limiter.wait()
            try:
                with self.session.get(
                    url, headers=headers, timeout=self.config.general.timeout, stream=True
                ) as resp:
                    resp.raise_for_status()
                    with target.open("wb") as fh:
                        for chunk in resp.iter_content(chunk_size=1 << 16):
                            fh.write(chunk)
                return target
            except (requests.RequestException, OSError) as exc:
                last_exc = exc
                time.sleep(min(2 ** attempt, 8))
        raise last_exc  # type: ignore[misc]

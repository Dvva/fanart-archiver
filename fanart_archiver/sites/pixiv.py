"""pixiv 适配器：按「自己的收藏」拉图。

实测（2026-12-09）：`cred` 同步到含 `PHPSESSID` 的 cookie 后，
`/ajax/user/self` 返回账号信息，`/ajax/user/<uid>/illusts/bookmarks` 一页 48 条、
字段齐全（id/title/userName/tags/xRestrict/pageCount），原图直链在 `/ajax/illust/<id>` 的
`body.urls.original`，下载必须带 `Referer: https://www.pixiv.net/`。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from ..config import Config
from ..credentials import read_cookie
from ..downloader import Downloader, RateLimiter
from ..models import Work
from ..storage import Storage
from .base import SiteAdapter

AJAX = "https://www.pixiv.net/ajax"
REFERER = "https://www.pixiv.net/"
_PAGE_RE = re.compile(r"_p(\d+)\.(jpg|jpeg|png|gif|webp)$", re.IGNORECASE)


def page_urls(original: str, page_count: int) -> list[str]:
    """把 `xxx_p0.png` 展开成每一页的直链；拿不到规律就只返回原串。"""
    hit = _PAGE_RE.search(original or "")
    if not hit:
        return [original] if original else []
    ext = hit.group(2).lower()
    head = original[: hit.start()]
    return [f"{head}_p{index}.{ext}" for index in range(max(page_count, 1))]


class PixivAdapter(SiteAdapter):
    name = "pixiv"

    def __init__(self, config: Config, storage: Storage):
        super().__init__(config, storage)
        self.session.headers["Referer"] = REFERER
        self.session.headers["Accept"] = "application/json"
        cookie = read_cookie(self.name)
        if cookie:
            self.session.headers["Cookie"] = cookie
        rate = self.site_config.rate or config.general.default_rate or 1.0
        self.limiter = RateLimiter(rate)

    def _get(self, path: str, params: dict | None = None) -> dict:
        self.limiter.wait()
        resp = self.session.get(
            f"{AJAX}{path}", params=params, timeout=self.config.general.timeout
        )
        resp.raise_for_status()
        return resp.json()

    def self_user(self) -> dict:
        # 注意：/ajax/user/self 不像其他 ajax 接口那样套 {error, body}，userData 在顶层
        data = self._get("/user/self")
        return data.get("userData") or (data.get("body") or {}).get("userData") or {}

    def test_capabilities(self) -> dict[str, dict]:
        result: dict[str, dict] = {
            "cookie": {
                "status": "ok" if self.session.headers.get("Cookie") else "no",
                "evidence": "已从 cred 读到 pixiv cookie" if self.session.headers.get("Cookie") else "cred 里没有可用 cookie",
                "blocked_by": "" if self.session.headers.get("Cookie") else "需要登录并同步 CookieCloud",
            }
        }
        try:
            user = self.self_user()
        except Exception as exc:  # noqa: BLE001
            result["login"] = {"status": "blocked", "evidence": f"user/self 失败：{exc}", "blocked_by": "网络或接口变更"}
            return result
        logged = bool(user.get("id"))
        result["login"] = {
            "status": "ok" if logged else "blocked",
            "evidence": (
                f"user/self id={user.get('id', '')}，name={user.get('name', '')}，xRestrict={user.get('xRestrict', '')}"
                if logged
                else "user/self 没有 userData"
            ),
            "blocked_by": "" if logged else "cookie 服务端不认（缺 PHPSESSID？），需要重新登录",
        }
        if logged:
            try:
                page = self._get(
                    f"/user/{user['id']}/illusts/bookmarks",
                    {"tag": "", "offset": 0, "limit": 1, "rest": "show", "lang": "zh"},
                )
                body = page.get("body") or {}
                works = body.get("works") or []
                result["bookmarks"] = {
                    "status": "ok" if works else "partial",
                    "evidence": f"收藏总数 {body.get('total', 0)}，本页 {len(works)} 条",
                    "blocked_by": "" if works else "收藏为空",
                }
            except Exception as exc:  # noqa: BLE001
                result["bookmarks"] = {"status": "blocked", "evidence": f"bookmarks 失败：{exc}", "blocked_by": "接口变更"}
        return result

    def list_works(self, user: str = "", max_items: int = 48, rest: str = "show", **kwargs) -> Iterable[Work]:
        """按收藏列表翻页；user 为空时用当前登录账号。rest=show 含非公开收藏。"""
        uid = str(user or "").strip()
        if not uid:
            uid = str(self.self_user().get("id") or "")
        if not uid:
            raise RuntimeError("没有指定用户 id，且当前 cookie 未登录")

        offset = 0
        yielded = 0
        page_size = 48
        while yielded < max_items:
            data = self._get(
                f"/user/{uid}/illusts/bookmarks",
                {"tag": "", "offset": offset, "limit": page_size, "rest": rest, "lang": "zh"},
            )
            if data.get("error"):
                raise RuntimeError(f"bookmarks 返回错误：{data.get('message')}")
            body = data.get("body") or {}
            works = body.get("works") or []
            if not works:
                return
            for item in works:
                yield Work(
                    site=self.name,
                    work_id=str(item.get("id")),
                    title=item.get("title") or "",
                    author=item.get("userName") or "",
                    author_id=str(item.get("userId") or ""),
                    tags=list(item.get("tags") or []),
                    r18=int(item.get("xRestrict") or 0) == 1,
                    page_count=int(item.get("pageCount") or 1),
                    created_at=item.get("createDate") or "",
                )
                yielded += 1
                if yielded >= max_items:
                    return
            offset += page_size
            if offset >= int(body.get("total") or 0):
                return

    def fetch_detail(self, work_id: str) -> Work:
        data = self._get(f"/illust/{work_id}", {"lang": "zh"})
        body = data.get("body") or {}
        page_count = int(body.get("pageCount") or 1)
        urls = page_urls((body.get("urls") or {}).get("original") or "", page_count)
        return Work(
            site=self.name,
            work_id=str(work_id),
            title=body.get("title") or "",
            author=body.get("userName") or "",
            author_id=str(body.get("userId") or ""),
            likes=int(body.get("likeCount") or 0),
            bookmarks=int(body.get("bookmarkCount") or 0),
            views=int(body.get("viewCount") or 0),
            tags=[t.get("tag", "") for t in ((body.get("tags") or {}).get("tags") or [])],
            urls=urls,
            r18=int(body.get("xRestrict") or 0) == 1,
            page_count=page_count,
            created_at=body.get("createDate") or "",
        )

    def download(self, work: Work) -> list[Path]:
        detail = self.fetch_detail(work.work_id)
        self.storage.upsert_work(detail)
        downloader = Downloader(self.config, self.storage)
        folder = downloader.dest_dir(
            self.name, detail.r18, detail.author, f"{work.work_id}_{detail.title}"
        )
        paths: list[Path] = []
        for index, url in enumerate(detail.urls, start=1):
            ext = (url.rsplit(".", 1)[-1] or "jpg").lower()
            other = "jpg" if ext not in ("jpg", "jpeg") else "png"
            candidates = [url, url[: url.rfind(".")] + f".{other}"]
            last_exc: Exception | None = None
            for candidate in candidates:
                try:
                    paths.append(
                        downloader.download(
                            candidate,
                            folder,
                            f"{index:02d}.{candidate.rsplit('.', 1)[-1]}",
                            referer=REFERER,
                            limiter=self.limiter,
                        )
                    )
                    last_exc = None
                    break
                except Exception as exc:  # noqa: BLE001
                    last_exc = exc
            if last_exc is not None:
                raise last_exc
        return paths

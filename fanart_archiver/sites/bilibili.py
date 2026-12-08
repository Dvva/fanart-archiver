"""bilibili 适配器：UP 主空间动态里的图文（draw / opus / article）。

实测（2026-12-09）：`cred` 同步到有效 cookie 后，`nav` 返回 isLogin=true，
`feed/space` 返回 code=0，且图文动态的 JSON 里直接带图片直链，无需再请求详情接口。
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from ..config import Config
from ..credentials import read_cookie
from ..downloader import Downloader, RateLimiter
from ..models import Work
from ..storage import Storage
from .base import SiteAdapter

API_NAV = "https://api.bilibili.com/x/web-interface/nav"
API_FEED = "https://api.bilibili.com/x/polymer/web-dynamic/v1/feed/space"

_EXT_RE = re.compile(r"\.(jpg|jpeg|png|webp|gif|avif)\b", re.IGNORECASE)
_DEFAULT_EXT = "jpg"


def _ext_from_url(url: str) -> str:
    """从图片直链里猜扩展名，猜不到按 jpg 处理。"""
    hit = _EXT_RE.search(url)
    return hit.group(1).lower() if hit else _DEFAULT_EXT


def _iter_majors(item: dict) -> Iterable[dict]:
    """取本条动态与转发原动态的 major 段。"""
    mods = (item.get("modules") or {}).get("module_dynamic") or {}
    if isinstance(mods.get("major"), dict):
        yield mods["major"]
    orig = item.get("orig")
    if isinstance(orig, dict):
        om = (orig.get("modules") or {}).get("module_dynamic") or {}
        if isinstance(om.get("major"), dict):
            yield om["major"]


def extract_images(item: dict) -> list[str]:
    """递归提取图片直链，兼容 draw / opus / article 三种结构，去重保序。"""
    urls: list[str] = []
    for major in _iter_majors(item):
        for pic in (major.get("draw") or {}).get("items") or []:
            src = pic.get("src") or ""
            if src:
                urls.append(src)
        for pic in (major.get("opus") or {}).get("pics") or []:
            url = pic.get("url") or ""
            if url:
                urls.append(url)
        for cover in (major.get("article") or {}).get("covers") or []:
            if cover:
                urls.append(cover)

    seen: set[str] = set()
    result: list[str] = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            result.append(url)
    return result


class BilibiliAdapter(SiteAdapter):
    name = "bilibili"

    def __init__(self, config: Config, storage: Storage):
        super().__init__(config, storage)
        self.session.headers["Referer"] = "https://www.bilibili.com/"
        cookie = read_cookie(self.name)
        if cookie:
            self.session.headers["Cookie"] = cookie
        rate = self.site_config.rate or config.general.default_rate or 1.0
        self.limiter = RateLimiter(rate)

    # ---------- 基础设施 ----------
    def _get_json(self, url: str, params: dict | None = None) -> dict:
        self.limiter.wait()
        resp = self.session.get(url, params=params, timeout=self.config.general.timeout)
        resp.raise_for_status()
        return resp.json()

    def nav(self) -> dict:
        """登录态探测，返回 nav 的 data 段（未登录时 isLogin=false）。"""
        data = self._get_json(API_NAV)
        return data.get("data") or {}

    # ---------- 能力探测 ----------
    def test_capabilities(self) -> dict[str, dict]:
        result: dict[str, dict] = {}
        has_cookie = bool(self.session.headers.get("Cookie"))
        result["cookie"] = {
            "status": "ok" if has_cookie else "no",
            "evidence": "已从 cred 读到 bilibili cookie" if has_cookie else "cred 里没有可用 cookie",
            "blocked_by": "" if has_cookie else "需要先登录 bilibili 并同步到 CookieCloud",
        }
        try:
            nav = self.nav()
        except Exception as exc:  # noqa: BLE001 - 探测接口，任何异常都记成证据
            result["login"] = {"status": "blocked", "evidence": f"nav 请求失败：{exc}", "blocked_by": "网络或接口变更"}
            return result
        logged = bool(nav.get("isLogin"))
        result["login"] = {
            "status": "ok" if logged else "blocked",
            "evidence": f"nav isLogin={logged}，uid={nav.get('mid', '')}，uname={nav.get('uname', '')}",
            "blocked_by": "" if logged else "cookie 服务端不认，需要重新登录并同步",
        }
        if logged:
            try:
                data = self._get_json(API_FEED, {"host_mid": str(nav.get("mid")), "features": "itemOpusStyle"})
                items = (data.get("data") or {}).get("items") or []
                with_img = sum(1 for it in items if extract_images(it))
                result["dynamics_feed"] = {
                    "status": "ok" if data.get("code") == 0 else "blocked",
                    "evidence": f"feed/space code={data.get('code')}，返回 {len(items)} 条，其中含图 {with_img} 条",
                    "blocked_by": "" if data.get("code") == 0 else str(data.get("message", "")),
                }
            except Exception as exc:  # noqa: BLE001
                result["dynamics_feed"] = {"status": "blocked", "evidence": f"feed/space 请求失败：{exc}", "blocked_by": "网络或接口变更"}
        return result

    # ---------- 业务实现 ----------
    def _to_work(self, item: dict) -> Work | None:
        urls = extract_images(item)
        if not urls:
            return None
        mods = item.get("modules") or {}
        author = mods.get("module_author") or {}
        dynamic = mods.get("module_dynamic") or {}
        desc = ((dynamic.get("desc") or {}).get("text") or "").strip()
        # 转发动态自带的正文经常只有「转发动态」四个字，此时借用原动态的正文当标题
        if not desc or desc == "转发动态":
            orig = item.get("orig") or {}
            orig_mods = (orig.get("modules") or {}).get("module_dynamic") or {}
            orig_desc = ((orig_mods.get("desc") or {}).get("text") or "").strip()
            if orig_desc:
                desc = orig_desc
        title = desc.splitlines()[0][:60] if desc else f"动态 {item.get('id_str', '')}"
        like = (((mods.get("module_stat") or {}).get("like") or {}).get("count")) or 0
        pub_ts = author.get("pub_ts") or 0
        created = ""
        if pub_ts:
            created = datetime.fromtimestamp(int(pub_ts), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return Work(
            site=self.name,
            work_id=str(item.get("id_str") or ""),
            title=title,
            author=author.get("name") or "",
            author_id=str(author.get("mid") or ""),
            likes=int(like),
            views=0,
            tags=[],
            urls=urls,
            r18=False,
            page_count=len(urls),
            created_at=created,
        )

    def list_works(self, user: str = "", max_items: int = 50, **kwargs) -> Iterable[Work]:
        """按空间动态翻页，产出含图作品。user 为 UP 主 mid，留空则用当前登录账号。"""
        mid = str(user or "").strip()
        if not mid:
            mid = str(self.nav().get("mid") or "")
        if not mid:
            raise RuntimeError("没有指定 UP 主 mid，且当前 cookie 未登录")

        offset = ""
        seen_works = 0
        while seen_works < max_items:
            params = {"host_mid": mid, "features": "itemOpusStyle"}
            if offset:
                params["offset"] = offset
            data = self._get_json(API_FEED, params)
            if data.get("code") != 0:
                raise RuntimeError(f"feed/space 失败：code={data.get('code')} {data.get('message', '')}")
            page = data.get("data") or {}
            items = page.get("items") or []
            if not items:
                break
            for item in items:
                work = self._to_work(item)
                if work is None:
                    continue
                yield work
                seen_works += 1
                if seen_works >= max_items:
                    return
            offset = str(page.get("offset") or "")
            if not page.get("has_more") or not offset:
                return

    def fetch_detail(self, work_id: str) -> Work:
        raise NotImplementedError("动态详情接口暂未实现；feed 里已含所需字段")

    def download(self, work: Work) -> list[Path]:
        """下载单个作品的全部图片，返回落盘路径。"""
        downloader = Downloader(self.config, self.storage)
        folder = downloader.dest_dir(
            self.name, work.r18, work.author, f"{work.work_id}_{work.title}"
        )
        paths: list[Path] = []
        for index, url in enumerate(work.urls, start=1):
            name = f"{index:02d}.{_ext_from_url(url)}"
            paths.append(
                downloader.download(
                    url,
                    folder,
                    name,
                    referer="https://www.bilibili.com/",
                    limiter=self.limiter,
                )
            )
        return paths

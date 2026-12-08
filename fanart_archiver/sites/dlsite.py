"""dlsite 适配器：收藏夹（お気に入り / wishlist）批量取样图。

实测（2026-12-09）：重新登录并同步 CookieCloud 后，`/maniax/mypage/wishlist`
返回 200，且页面里两处数据足够——渲染好的 `<dd class="work_name">` / `<dd class="maker_name">`
给标题与社团名，`data-samples='[...]'` 属性里直接内嵌每条作品的样品图直链与尺寸。
所以不需要逐作品再抓详情页。
"""

from __future__ import annotations

import html as html_mod
import json
import re
from pathlib import Path
from typing import Iterable

from ..config import Config
from ..credentials import read_cookie
from ..downloader import Downloader, RateLimiter
from ..models import Work
from ..storage import Storage
from .base import SiteAdapter

BASE = "https://www.dlsite.com/maniax"
WISHLIST = f"{BASE}/mypage/wishlist"

_SAMPLES_RE = re.compile(r"data-samples='(\[.*?\])'", re.S)
_TITLE_RE = re.compile(r'product_id/([A-Z]{2}\d+)\.html">(.*?)</a>', re.S)
_MAKER_RE = re.compile(r'maker_id/[^"/]+\.html">(.*?)</a>', re.S)
_EXT_RE = re.compile(r"\.(jpg|jpeg|png|webp|gif)\b", re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(fragment: str) -> str:
    """去标签 + 反转义 + 压缩空白。"""
    text = _TAG_RE.sub("", fragment or "")
    text = html_mod.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _normalize_img(url: str) -> str:
    """把 JSON 里的 `\\/\\/img...` 还原成 https 直链。"""
    fixed = url.replace("\\/", "/")
    if fixed.startswith("//"):
        fixed = "https:" + fixed
    return fixed


def _ext_from_url(url: str) -> str:
    hit = _EXT_RE.search(url)
    return hit.group(1).lower() if hit else "jpg"


def parse_wishlist(page_html: str) -> dict[str, dict]:
    """把收藏页拆成 {product_id: {title, author, images}}。"""
    titles: dict[str, dict] = {}
    for chunk in page_html.split('<dd class="work_name">')[1:]:
        hit = _TITLE_RE.search(chunk)
        if not hit:
            continue
        product_id, title = hit.group(1), _clean(hit.group(2))
        maker = _MAKER_RE.search(chunk)
        titles[product_id] = {
            "title": title,
            "author": _clean(maker.group(1)) if maker else "",
            "images": [],
        }

    hit = _SAMPLES_RE.search(page_html)
    if hit:
        try:
            samples = json.loads(hit.group(1))
        except json.JSONDecodeError:
            samples = []
        for entry in samples:
            product_id = entry.get("productId") or ""
            slot = titles.setdefault(product_id, {"title": "", "author": "", "images": []})
            mains: list[str] = []
            smps: list[str] = []
            for image in entry.get("sampleImages") or []:
                url = _normalize_img(image.get("thumb") or "")
                if not url:
                    continue
                if "_img_main" in url:
                    mains.append(url)
                else:
                    smps.append(url)
            # 有样品图就只取样品图，封面图（_img_main）通常只是低清缩略图
            slot["images"] = smps or mains
    return titles


class DlsiteAdapter(SiteAdapter):
    name = "dlsite"

    def __init__(self, config: Config, storage: Storage):
        super().__init__(config, storage)
        self.session.headers["Referer"] = "https://www.dlsite.com/"
        cookie = read_cookie(self.name)
        if cookie:
            self.session.headers["Cookie"] = cookie
        rate = self.site_config.rate or config.general.default_rate or 1.0
        self.limiter = RateLimiter(rate)

    def _get_html(self, url: str) -> str:
        self.limiter.wait()
        resp = self.session.get(url, timeout=self.config.general.timeout, allow_redirects=False)
        if resp.status_code in (301, 302, 303, 307):
            raise RuntimeError(f"{url} 被重定向到 {resp.headers.get('Location', '?')}，大概率 cookie 已失效")
        resp.raise_for_status()
        return resp.text

    def test_capabilities(self) -> dict[str, dict]:
        result: dict[str, dict] = {
            "cookie": {
                "status": "ok" if self.session.headers.get("Cookie") else "no",
                "evidence": "已从 cred 读到 dlsite cookie" if self.session.headers.get("Cookie") else "cred 里没有可用 cookie",
                "blocked_by": "" if self.session.headers.get("Cookie") else "需要登录并同步 CookieCloud",
            }
        }
        try:
            page = self._get_html(WISHLIST)
        except Exception as exc:  # noqa: BLE001
            result["login"] = {"status": "blocked", "evidence": f"wishlist 打不开：{exc}", "blocked_by": "cookie 失效或接口变更"}
            return result
        parsed = parse_wishlist(page)
        with_img = sum(1 for v in parsed.values() if v["images"])
        result["login"] = {
            "status": "ok" if parsed else "blocked",
            "evidence": f"wishlist 返回 {len(parsed)} 条，其中 {with_img} 条含样品图",
            "blocked_by": "" if parsed else "收藏夹为空或未登录",
        }
        return result

    def list_works(self, user: str = "", max_items: int = 30, page: int = 1, **kwargs) -> Iterable[Work]:
        url = WISHLIST if page <= 1 else f"{WISHLIST}/page/{page}"
        parsed = parse_wishlist(self._get_html(url))
        count = 0
        for product_id, info in parsed.items():
            if not info["images"]:
                continue
            yield Work(
                site=self.name,
                work_id=product_id,
                title=info["title"] or product_id,
                author=info["author"],
                urls=info["images"],
                r18=True,  # maniax 站全部为 R18
                page_count=len(info["images"]),
            )
            count += 1
            if count >= max_items:
                return

    def fetch_detail(self, work_id: str) -> Work:
        raise NotImplementedError("收藏页已含样品图，暂不需要单独详情接口")

    def download(self, work: Work) -> list[Path]:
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
                    referer="https://www.dlsite.com/",
                    limiter=self.limiter,
                )
            )
        return paths

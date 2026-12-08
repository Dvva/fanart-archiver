"""xiaohongshu 适配器：占位。

实测（2026-12-09）：cookie（a1 / web_session / xsecappid）登录态有效，
网页 `__INITIAL_STATE__` 里 `loggedIn: true`；但用户主页 HTML 里没有任何笔记数据，
内容全部由带 `x-s` / `x-t` 签名的 edith API 渲染，且新接口还要 `xsec_token`。
本版不做签名实现，先保留能力台账。
"""

from __future__ import annotations

import re

from ..config import Config
from ..credentials import read_cookie
from ..downloader import RateLimiter
from ..models import Work
from ..storage import Storage
from .base import SiteAdapter

EXPLORE = "https://www.xiaohongshu.com/explore"
_LOGGED_RE = re.compile(r'"loggedIn"\s*:\s*(true|false)')


class XiaohongshuAdapter(SiteAdapter):
    name = "xiaohongshu"

    def __init__(self, config: Config, storage: Storage):
        super().__init__(config, storage)
        self.session.headers["Referer"] = "https://www.xiaohongshu.com/"
        cookie = read_cookie(self.name)
        if cookie:
            self.session.headers["Cookie"] = cookie
        rate = self.site_config.rate or config.general.default_rate or 1.0
        self.limiter = RateLimiter(rate)

    def test_capabilities(self) -> dict[str, dict]:
        result: dict[str, dict] = {
            "cookie": {
                "status": "ok" if self.session.headers.get("Cookie") else "no",
                "evidence": "已从 cred 读到 xiaohongshu cookie" if self.session.headers.get("Cookie") else "cred 里没有可用 cookie",
                "blocked_by": "" if self.session.headers.get("Cookie") else "需要登录并同步 CookieCloud",
            }
        }
        try:
            self.limiter.wait()
            resp = self.session.get(EXPLORE, timeout=self.config.general.timeout)
            html = resp.text
        except Exception as exc:  # noqa: BLE001
            result["login"] = {"status": "blocked", "evidence": f"explore 请求失败：{exc}", "blocked_by": "网络异常"}
            return result
        hit = _LOGGED_RE.search(html)
        logged = bool(hit and hit.group(1) == "true")
        result["login"] = {
            "status": "ok" if logged else "blocked",
            "evidence": f"explore HTTP {resp.status_code}，loggedIn={hit.group(1) if hit else '未找到'}",
            "blocked_by": "" if logged else "cookie 服务端不认，需要重新登录",
        }
        result["api"] = {
            "status": "blocked",
            "evidence": "主页 HTML 0 个 noteId；内容全部由 x-s/x-t 签名 API 返回，新接口还需 xsec_token",
            "blocked_by": "未实现 x-s 签名与 xsec_token 获取（本版跳过）",
        }
        return result

    def list_works(self, user: str = "", max_items: int = 20, **kwargs) -> list[Work]:
        raise NotImplementedError("xiaohongshu 需要 x-s 签名，本版未实现")

    def fetch_detail(self, work_id: str) -> Work:
        raise NotImplementedError("xiaohongshu 需要 x-s 签名，本版未实现")

    def download(self, work: Work):
        raise NotImplementedError("xiaohongshu 需要 x-s 签名，本版未实现")

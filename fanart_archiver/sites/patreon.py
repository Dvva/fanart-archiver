"""patreon 适配器：占位。

实测（2026-12-09）：重新登录后 cookie 有了 `session_id`，但 `https://www.patreon.com/home`
仍然 403，返回 Cloudflare 的「Just a moment...」挑战页。`cf_clearance` 绑定 UA / 出口 IP /
TLS 指纹，`requests` 的 TLS 栈过不去，需要 curl_cffi 或 playwright。本版先保留台账。
"""

from __future__ import annotations

from ..config import Config
from ..credentials import read_cookie
from ..downloader import RateLimiter
from ..models import Work
from ..storage import Storage
from .base import SiteAdapter

HOME = "https://www.patreon.com/home"


class PatreonAdapter(SiteAdapter):
    name = "patreon"

    def __init__(self, config: Config, storage: Storage):
        super().__init__(config, storage)
        self.session.headers["Referer"] = "https://www.patreon.com/"
        cookie = read_cookie(self.name)
        if cookie:
            self.session.headers["Cookie"] = cookie
        rate = self.site_config.rate or config.general.default_rate or 1.0
        self.limiter = RateLimiter(rate)

    def test_capabilities(self) -> dict[str, dict]:
        result: dict[str, dict] = {
            "cookie": {
                "status": "ok" if self.session.headers.get("Cookie") else "no",
                "evidence": "已从 cred 读到 patreon cookie" if self.session.headers.get("Cookie") else "cred 里没有可用 cookie",
                "blocked_by": "" if self.session.headers.get("Cookie") else "需要登录并同步 CookieCloud",
            }
        }
        try:
            self.limiter.wait()
            resp = self.session.get(HOME, timeout=self.config.general.timeout)
            status = resp.status_code
            text = resp.text[:2000]
        except Exception as exc:  # noqa: BLE001
            result["access"] = {"status": "blocked", "evidence": f"请求失败：{exc}", "blocked_by": "网络异常"}
            return result
        blocked_by_cf = status == 403 and "Just a moment" in text
        result["access"] = {
            "status": "blocked" if blocked_by_cf or status >= 400 else "ok",
            "evidence": f"/home HTTP {status}" + ("，命中 Cloudflare 挑战页" if blocked_by_cf else ""),
            "blocked_by": "Cloudflare TLS 指纹校验，需 curl_cffi 或 playwright" if blocked_by_cf else "",
        }
        return result

    def list_works(self, user: str = "", max_items: int = 20, **kwargs) -> list[Work]:
        raise NotImplementedError("patreon 被 Cloudflare 拦截，本版未实现")

    def fetch_detail(self, work_id: str) -> Work:
        raise NotImplementedError("patreon 被 Cloudflare 拦截，本版未实现")

    def download(self, work: Work):
        raise NotImplementedError("patreon 被 Cloudflare 拦截，本版未实现")

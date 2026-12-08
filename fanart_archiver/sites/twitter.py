"""twitter/X 适配器：占位，等批次 2 实测后填充。"""

from __future__ import annotations

from .base import SiteAdapter


class TwitterAdapter(SiteAdapter):
    name = "twitter"

    def test_capabilities(self) -> dict[str, dict]:
        # 2026-12-09 批次 2 实测：站可达（x.com 200），但免登录拿不到内容。
        return {
            "profile_timeline": {
                "status": "blocked",
                "evidence": "cookie 有效（x.com/home 200），但用户确认该推特账号已被封禁",
                "blocked_by": "账号封禁，本版放弃 X",
            },
            "bookmarks": {
                "status": "blocked",
                "evidence": "有 TwitterBookmarkExtractor，但未登录不可用",
                "blocked_by": "需要 cookie",
            },
            "likes": {
                "status": "blocked",
                "evidence": "有 TwitterLikesExtractor，但未登录不可用",
                "blocked_by": "需要 cookie",
            },
            "gallery_dl": {
                "status": "partial",
                "evidence": "1.32.2 自带 timeline/bookmark/likes/search extractor，全需 cookie",
                "blocked_by": "cookie",
            },
        }

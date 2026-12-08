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
                "evidence": "gallery-dl 返回空列表（仅 meta 条目）；syndication timeline 端点无响应",
                "blocked_by": "需要 cookie / auth_token；cred 中 twitter 为 empty",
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

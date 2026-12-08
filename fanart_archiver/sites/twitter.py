"""twitter/X 适配器：占位，等批次 2 实测后填充。"""

from __future__ import annotations

from .base import SiteAdapter


class TwitterAdapter(SiteAdapter):
    name = "twitter"

    def test_capabilities(self) -> dict[str, dict]:
        # 批次 2 实测前，全部标记 untested；实测后把结论写进这里和 docs。
        return {
            "profile_timeline": {"status": "untested", "evidence": "", "blocked_by": ""},
            "bookmarks": {"status": "untested", "evidence": "", "blocked_by": ""},
            "likes": {"status": "untested", "evidence": "", "blocked_by": ""},
            "gallery_dl": {"status": "untested", "evidence": "", "blocked_by": ""},
        }

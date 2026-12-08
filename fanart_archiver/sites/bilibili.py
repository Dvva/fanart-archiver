"""bilibili 适配器：占位，批次 3 实测后填充。"""

from __future__ import annotations

from .base import SiteAdapter


class BilibiliAdapter(SiteAdapter):
    name = "bilibili"

    def test_capabilities(self) -> dict[str, dict]:
        return {
            "dynamics_opus": {"status": "untested", "evidence": "", "blocked_by": ""},
            "article": {"status": "untested", "evidence": "", "blocked_by": ""},
            "gallery_dl": {"status": "untested", "evidence": "", "blocked_by": ""},
        }

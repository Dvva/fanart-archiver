"""pixiv 适配器：本版只留占位。

免登录接口（榜单 / 搜索 / 作品详情）已在 docs/站点能力实测.md 验证：
- 榜单：GET /ranking.php?mode=daily&format=json
- 详情：GET /ajax/illust/{id}
- 搜索：GET /ajax/search/artworks/{word}

阻塞：图片 URL 与收藏夹都要登录态（refresh-token），本版先不做。
"""

from __future__ import annotations

from ..models import Work
from .base import SiteAdapter


class PixivAdapter(SiteAdapter):
    name = "pixiv"

    def test_capabilities(self) -> dict[str, dict]:
        return {
            "ranking": {
                "status": "ok",
                "evidence": "免登录 200，contents[] 含 illust_id/tags/page_count",
                "blocked_by": "",
            },
            "search": {
                "status": "partial",
                "evidence": "免登录 200，但列表 likeCount 为 null，阈值过滤需逐条查详情",
                "blocked_by": "",
            },
            "detail": {
                "status": "ok",
                "evidence": "GET /ajax/illust/{id} 免登录 200，字段齐全",
                "blocked_by": "",
            },
            "image_download": {
                "status": "blocked",
                "evidence": "免登录 body.urls 全为 null",
                "blocked_by": "refresh-token / 登录态（本版跳过）",
            },
            "bookmarks": {
                "status": "blocked",
                "evidence": "收藏夹需登录",
                "blocked_by": "refresh-token / 登录态（本版跳过）",
            },
        }

    def list_works(self, **kwargs) -> list[Work]:
        raise NotImplementedError("pixiv 本版只留占位，不实现 list_works")

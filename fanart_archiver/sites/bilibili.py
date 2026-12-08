"""bilibili 适配器：占位，批次 3 实测后填充。"""

from __future__ import annotations

from .base import SiteAdapter


class BilibiliAdapter(SiteAdapter):
    name = "bilibili"

    def test_capabilities(self) -> dict[str, dict]:
        # 2026-12-09 批次 3 实测：cookie 在 cred 里显示 ok，但服务端已失效。
        return {
            "dynamics_opus": {
                "status": "blocked",
                "evidence": "CookieCloud 有 33 字段并已 cred pull，但 nav 仍 isLogin=false；动态接口直连/代理均 412",
                "blocked_by": "SESSDATA 服务端不认（疑似同步了旧会话），或需设备/IP 绑定",
            },
            "article": {
                "status": "partial",
                "evidence": "gallery-dl 1.32.2 有 BilibiliArticle / BilibiliUserArticles extractor，示例 URL 为 /opus/<id>",
                "blocked_by": "未带登录态实测",
            },
            "gallery_dl": {
                "status": "partial",
                "evidence": "支持专栏/opus；动态图片需自写（原判断成立）",
                "blocked_by": "",
            },
        }

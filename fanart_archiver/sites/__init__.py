"""站点适配器注册表：按名字取适配器。"""

from __future__ import annotations

from ..config import Config
from ..storage import Storage
from .base import SiteAdapter

_REGISTRY = {
    "pixiv": "fanart_archiver.sites.pixiv:PixivAdapter",
    "twitter": "fanart_archiver.sites.twitter:TwitterAdapter",
    "bilibili": "fanart_archiver.sites.bilibili:BilibiliAdapter",
    "dlsite": "fanart_archiver.sites.dlsite:DlsiteAdapter",
    "xiaohongshu": "fanart_archiver.sites.xiaohongshu:XiaohongshuAdapter",
    "patreon": "fanart_archiver.sites.patreon:PatreonAdapter",
}


def available() -> list[str]:
    return sorted(_REGISTRY)


def get_adapter(name: str, config: Config, storage: Storage) -> SiteAdapter:
    """懒加载：没启用的站点也能列出，但不 import 其实现。"""
    if name not in _REGISTRY:
        raise KeyError(f"未知站点：{name}（可用：{', '.join(available())}）")
    module_path, cls_name = _REGISTRY[name].split(":")
    module = __import__(module_path, fromlist=[cls_name])
    cls = getattr(module, cls_name)
    return cls(config, storage)

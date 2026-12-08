"""站点适配器基类。每个站点一个文件，统一实现这四个方法。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterable

import requests

from ..config import Config
from ..models import Work
from ..storage import Storage


class SiteAdapter(ABC):
    """站点适配器接口。

    - ``test_capabilities()``：免登录能力探测，结果写 ``site_capability`` 表。
    - ``list_works()``：列表源（收藏夹/榜单/搜索），产出 Work（可能不含点赞）。
    - ``fetch_detail()``：拿单个作品完整字段（点赞数等）。
    - ``download()``：落盘，返回文件路径列表。
    """

    name: str = ""

    def __init__(self, config: Config, storage: Storage):
        self.config = config
        self.storage = storage
        self.session = requests.Session()
        if config.general.proxy:
            proxies = {"http": config.general.proxy, "https": config.general.proxy}
            self.session.proxies.update(proxies)
        self.session.headers["User-Agent"] = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) fanart-archiver/0.1"
        )

    @property
    def site_config(self):
        return self.config.site(self.name)

    @property
    def enabled(self) -> bool:
        return bool(self.site_config.enabled)

    @abstractmethod
    def test_capabilities(self) -> dict[str, dict]:
        """返回 {能力名: {status, evidence, blocked_by}}，status 取值 ok/partial/no/blocked/untested。"""

    def list_works(self, **kwargs) -> Iterable[Work]:
        raise NotImplementedError(f"{self.name} 未实现 list_works")

    def fetch_detail(self, work_id: str) -> Work:
        raise NotImplementedError(f"{self.name} 未实现 fetch_detail")

    def download(self, work: Work) -> list[Path]:
        raise NotImplementedError(f"{self.name} 未实现 download")

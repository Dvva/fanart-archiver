"""配置加载：config.toml → Config 对象。"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_NAME = "config.toml"


@dataclass(slots=True)
class GeneralConfig:
    download_root: str = "D:/__Fanart"
    default_min_likes: int = 50
    proxy: str = ""
    timeout: int = 30
    retries: int = 3
    default_rate: float = 1.0


@dataclass(slots=True)
class DedupConfig:
    enable_content_hash: bool = True
    enable_perceptual_hash: bool = False


@dataclass(slots=True)
class SiteConfig:
    """单站点配置；未写的站点用默认值。"""

    enabled: bool = False
    weight: float = 1.0
    min_likes: int = 0
    rate: float = 0.0  # 0 表示沿用 general.default_rate


@dataclass(slots=True)
class Config:
    general: GeneralConfig = field(default_factory=GeneralConfig)
    dedup: DedupConfig = field(default_factory=DedupConfig)
    sites: dict[str, SiteConfig] = field(default_factory=dict)
    base_dir: Path = field(default_factory=Path.cwd)

    def site(self, name: str) -> SiteConfig:
        return self.sites.get(name, SiteConfig())

    @property
    def db_path(self) -> Path:
        return self.base_dir / "data" / "fanart.db"


def find_config_path(root: Path) -> Path | None:
    """依次找显式路径、当前目录、仓库根。"""
    candidate = root / DEFAULT_CONFIG_NAME
    return candidate if candidate.exists() else None


def load_config(path: Path | None = None, root: Path | None = None) -> Config:
    """读 TOML；文件不存在则返回默认配置（不报错，方便首次运行）。"""
    base = (root or Path.cwd()).resolve()
    cfg_path = path or find_config_path(base)
    data: dict = {}
    if cfg_path and cfg_path.exists():
        with cfg_path.open("rb") as fh:
            data = tomllib.load(fh)

    general = GeneralConfig(**_pick(data.get("general", {}), GeneralConfig))
    dedup = DedupConfig(**_pick(data.get("dedup", {}), DedupConfig))
    sites = {
        name: SiteConfig(**_pick(vals, SiteConfig)) for name, vals in data.get("sites", {}).items()
    }
    return Config(general=general, dedup=dedup, sites=sites, base_dir=base)


def _pick(src: dict, cls) -> dict:
    """只取 dataclass 认识的键，未知键忽略（避免配置写错就崩）。"""
    known = set(cls.__dataclass_fields__)
    return {k: v for k, v in src.items() if k in known}

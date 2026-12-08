"""凭据读取：按 `rules/22-凭据镜像与分发.md` 从 cred 镜像读 cookie。

约定：
- 长期脚本**从镜像文件读**，不 `subprocess` 调 `cred get`（依赖 PATH、慢、拿不到结构化内容）；
- 镜像由 `cred pull` / `cred refresh` 写，脚本只读；
- 读到的 cookie 只放内存，不进日志、不进仓库、不复制到项目目录。
"""

from __future__ import annotations

from pathlib import Path


def _cred_home() -> Path:
    return Path.home() / ".config" / "cred"


def read_cookie(site: str) -> str:
    """读站点的 cookie 串（`k=v; k=v`）。

    `mirror/<site>/cookie.txt` 优先，回退 `sites/<site>/cookie.txt`；
    两份都不存在（站点没拉过 / 没登录）返回空串，由调用方按未登录降级。
    """
    for path in (
        _cred_home() / "mirror" / site / "cookie.txt",
        _cred_home() / "sites" / site / "cookie.txt",
    ):
        try:
            if path.is_file():
                return path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
    return ""


def has_cookie(site: str) -> bool:
    """是否拿到了非空 cookie。"""
    return bool(read_cookie(site))

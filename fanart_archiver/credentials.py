"""凭据获取：统一走外部 `cred` CLI，本仓库不保存任何明文 cookie。"""

from __future__ import annotations

import json
import shutil
import subprocess


def cred_get(site: str, timeout: int = 20) -> str:
    """取某站点的 cookie 字符串（`cred get <site>` 的 value 字段）。

    任何异常都返回空串，让调用方按「未登录」降级处理，不把 cookie 打进日志。
    """
    exe = shutil.which("cred")
    if not exe:
        return ""
    try:
        proc = subprocess.run(
            [exe, "get", site],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if proc.returncode != 0:
        return ""
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return ""
    if not isinstance(data, dict):
        return ""
    return str(data.get("value") or "").strip()


def has_cookie(site: str) -> bool:
    """是否拿到了非空 cookie。"""
    return bool(cred_get(site))

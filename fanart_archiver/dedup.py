"""三层去重：作品级 → 内容哈希 → 感知哈希（可选，需 Pillow）。"""

from __future__ import annotations

import hashlib
from pathlib import Path

from .storage import Storage


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    """流式计算文件 sha256，避免大图吃内存。"""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def phash_file(path: Path) -> str:
    """感知哈希占位：需要 Pillow，未安装时返回空串（调用方跳过）。"""
    try:
        from PIL import Image  # type: ignore[import-not-found]
    except ImportError:
        return ""
    with Image.open(path) as img:
        img = img.convert("L").resize((8, 8))
        pixels = list(img.getdata())
    avg = sum(pixels) / len(pixels)
    bits = "".join("1" if p > avg else "0" for p in pixels)
    return f"{int(bits, 2):016x}"


class Deduper:
    """判定作品/文件是否已入库。"""

    def __init__(self, storage: Storage, enable_content_hash: bool = True):
        self.storage = storage
        self.enable_content_hash = enable_content_hash
        self._seen_hashes: set[str] = set()

    def is_duplicate_work(self, site: str, work_id: str) -> bool:
        return self.storage.has_work(site, work_id)

    def is_duplicate_content(self, sha256: str) -> bool:
        if not self.enable_content_hash or not sha256:
            return False
        if sha256 in self._seen_hashes:
            return True
        if self.storage.has_hash(sha256):
            self._seen_hashes.add(sha256)
            return True
        return False

    def remember(self, sha256: str) -> None:
        if sha256:
            self._seen_hashes.add(sha256)

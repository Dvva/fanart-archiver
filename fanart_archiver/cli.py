"""命令行入口：fanart --help 查看全部子命令。"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from . import __version__
from .config import load_config
from .sites import available, get_adapter
from .storage import Storage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fanart",
        description="fanart-archiver：跨站点同人图归档工具",
    )
    parser.add_argument("--version", action="version", version=f"fanart-archiver {__version__}")
    parser.add_argument("--config", type=Path, help="配置文件路径（默认 ./config.toml）")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("config", help="查看/校验配置").add_argument(
        "action", choices=["show", "check"], nargs="?", default="show"
    )
    sub.add_parser("sites", help="列出站点适配器与启用状态")
    st = sub.add_parser("site-test", help="跑站点免登录能力探测")
    st.add_argument("site", help="站点名，如 twitter / bilibili")
    st.add_argument("--json", action="store_true", help="输出 JSON")

    pl = sub.add_parser("pull", help="拉取某站点的作品并下载")
    pl.add_argument("site", help="站点名，如 bilibili")
    pl.add_argument("--user", default="", help="目标用户 ID（bilibili 为 UP 主 mid；留空用当前登录账号）")
    pl.add_argument("--max", type=int, default=20, dest="max_items", help="最多取多少个作品（默认 20）")
    pl.add_argument("--min-likes", type=int, default=0, help="只下载点赞数不低于该值的作品")
    pl.add_argument("--dry-run", action="store_true", help="只列出，不下载")
    return parser


def cmd_config(cfg, action: str) -> int:
    g = cfg.general
    print(f"config: {'找到' if cfg.sites or g.download_root else '默认值'}")
    print(f"  download_root : {g.download_root}")
    print(f"  default_min_likes: {g.default_min_likes}")
    print(f"  proxy         : {g.proxy or '(直连)'}")
    print(f"  timeout/retries: {g.timeout}s / {g.retries}")
    print(f"  db            : {cfg.db_path}")
    if action == "check":
        print(f"  站点配置      : {', '.join(sorted(cfg.sites)) or '(无)'}")
    return 0


def cmd_sites(cfg) -> int:
    for name in available():
        sc = cfg.site(name)
        state = "启用" if sc.enabled else "停用"
        print(f"  {name:<10} {state}  weight={sc.weight}  min_likes={sc.min_likes}")
    return 0


def cmd_site_test(cfg, storage: Storage, site: str, as_json: bool) -> int:
    adapter = get_adapter(site, cfg, storage)
    result = adapter.test_capabilities()
    for cap, info in result.items():
        storage.set_capability(
            site,
            cap,
            info.get("status", "untested"),
            info.get("evidence", ""),
            info.get("blocked_by", ""),
        )
    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(f"{site} 能力探测：")
    for cap, info in result.items():
        print(f"  {cap:<20} {info.get('status', 'untested'):<8} {info.get('evidence', '')}")
    return 0


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cmd_pull(cfg, storage: Storage, site: str, user: str, max_items: int, min_likes: int, dry_run: bool) -> int:
    """通用拉取流程：列作品 → 过滤 → 下载 → 入库。"""
    adapter = get_adapter(site, cfg, storage)
    try:
        works = list(adapter.list_works(user=user, max_items=max_items))
    except Exception as exc:  # noqa: BLE001 - 站点实现差异大，统一兜底
        print(f"[错误] {site} 取列表失败：{exc}")
        return 2

    print(f"{site}: 拉到 {len(works)} 个候选作品")
    total = kept = skipped = failed = 0
    for work in works:
        total += 1
        if work.likes < min_likes:
            print(f"  跳过（点赞 {work.likes} < {min_likes}）{work.work_id} {work.title}")
            skipped += 1
            continue
        if storage.download_status(site, work.work_id) == "ok":
            print(f"  跳过（已下载）{work.work_id}")
            skipped += 1
            continue
        if dry_run:
            print(f"  [dry-run] {work.work_id} 图 {work.page_count} 张 赞 {work.likes} 《{work.title}》")
            kept += 1
            continue

        storage.upsert_work(work)
        try:
            paths = adapter.download(work)
        except Exception as exc:  # noqa: BLE001
            storage.mark_download(site, work.work_id, "failed", str(exc)[:200])
            print(f"  失败 {work.work_id}：{exc}")
            failed += 1
            continue
        for path in paths:
            storage.add_file(site, work.work_id, str(path), sha256=_sha256(path), size=path.stat().st_size)
        storage.mark_download(site, work.work_id, "ok")
        kept += 1
        print(f"  完成 {work.work_id} → {len(paths)} 个文件《{work.title}》")

    print(f"汇总：候选 {total}，下载 {kept}，跳过 {skipped}，失败 {failed}")
    return 0 if failed == 0 else 1


def _force_utf8() -> None:
    """Windows 控制台默认 cp936，中文会乱码；统一按 UTF-8 输出。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    args = build_parser().parse_args(argv)
    cfg = load_config(args.config)
    if args.command == "config":
        return cmd_config(cfg, args.action)
    storage = Storage(cfg.db_path)
    try:
        if args.command == "sites":
            return cmd_sites(cfg)
        if args.command == "site-test":
            return cmd_site_test(cfg, storage, args.site, args.json)
        if args.command == "pull":
            return cmd_pull(
                cfg,
                storage,
                args.site,
                args.user,
                args.max_items,
                args.min_likes,
                args.dry_run,
            )
    finally:
        storage.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

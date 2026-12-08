# fanart-archiver

跨站点同人图归档工具：批量拉取、三层去重、重命名、按站点分级下载。

> 本版（0.1.x）先做骨架：配置、SQLite、去重、下载器、站点适配器接口。
> **pixiv 本版只留占位**（登录态/收藏夹暂不做），优先打通 twitter → bilibili → 其他站点。

## 安装

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
copy config.example.toml config.toml   # 然后改 download_root / proxy
```

## 用法

```powershell
fanart --version
fanart config show
fanart sites                 # 列出已注册的站点适配器
fanart site-test twitter     # 跑该站的免登录能力探测
```

## 站点状态

| 站点 | 状态 | 说明 |
|---|---|---|
| pixiv | 占位 | 本版不做登录态；免登录接口已实测于 `docs/站点能力实测.md` |
| twitter | 待测 | 批次 2 |
| bilibili | 待测 | 批次 3 |
| 其他 | 待测 | 见 docs 批次表 |

## 目录

```
fanart_archiver/
├─ cli.py         # 命令行入口
├─ config.py      # TOML 配置
├─ models.py      # Work 数据类
├─ storage.py     # SQLite：works / files / history / site_capability
├─ dedup.py       # 三层去重
├─ downloader.py  # 限速、重试、命名、落盘
└─ sites/         # 站点适配器（每个站点一个文件）
```

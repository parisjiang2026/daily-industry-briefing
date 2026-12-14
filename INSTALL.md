# 安装说明

## 环境要求

- **Python ≥ 3.10**
- **Pillow ≥ 10.0**
- 一套可用中文字体（macOS / 常见 Linux 发行版 / Windows 多已自带；否则需自行指定）

本引擎不访问网络、不需要任何 API Key、不需要云服务。

## 方式一：pip 安装（推荐）

```bash
cd daily-industry-briefing
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
python -m daily_brief selftest
```

安装后可在任意目录使用命令：

```bash
daily-brief --help
daily-brief selftest
```

## 方式二：免安装直接运行

```bash
PYTHONPATH=src python3 -m daily_brief selftest
```

## 安装开发依赖并跑测试

```bash
pip install -e '.[dev]'
pytest -v
```

---

## 字体配置

引擎按以下顺序探测中文字体：

1. 命令行 `--font` 参数
2. 环境变量 `DIB_FONT_PATH`
3. macOS：Hiragino Sans GB / STHeiti / PingFang
4. Linux：Noto Sans CJK / 文泉驿 / AR PL UMing
5. Windows：微软雅黑 / 黑体

TTC 字体集合可用 `路径:常规索引:粗体索引` 指定，例如：

```bash
DIB_FONT_PATH="/System/Library/Fonts/Hiragino Sans GB.ttc:0:2" \
  python -m daily_brief selftest
```

若找不到字体，会明确报错：

```
RuntimeError: No CJK font found. Set the environment variable DIB_FONT_PATH=...
```

**注意**：Linux / Windows 的字体路径仅为候选探测，尚未在那些平台实测。若渲染出现方框（豆腐块），请用 `DIB_FONT_PATH` 指定本机可用的中文字体。

---

## 命令参考

```
daily-brief check-profile <profile.json>      校验 profile
daily-brief parse --markdown f.md --profile p.json    Markdown -> 卡片 JSON
daily-brief verify <payload.json>             运行事实核验（有错误时退出码 1）
daily-brief render --profile p.json --data d.json --out DIR [--date YYYY-MM-DD] [--manifest f.json]
daily-brief selftest [--out DIR]              渲染内置合成示例
```

通用参数：
- `--font`：字体路径覆盖
- `--date`：报头日期（默认今天）；内容回溯日写在 data 的 `content_date`

## 输出

`render` 按 profile 中 `sections[].file` 的顺序输出 PNG。若有页面超过 `height_budget`，会打印到 stderr，但命令仍返回 0 —— 调用方应检查 `--manifest` 中的 `ok` 字段决定是否交付。

## 常见问题

**Q：为什么 `verify` 命令返回 1？**
A：`profiles/example/verification_sample.json` 故意包含标为 `BAD-EXAMPLE` 的错误样本用于演示。正常数据应返回 0。

**Q：能直接用于公众号发布吗？**
A：不能，也不建议。本引擎只生成图片。发布器（含凭证）被刻意排除，请自行实现并妥善保管凭证。

**Q：数据从哪来？**
A：由使用方决定。本引擎不抓取、不内置任何真实数据源。请遵守你所使用数据源的服务条款与授权范围。

# daily-industry-briefing

**通用 AI 行业晨报生成引擎** — 配置驱动、带事实核验规则、输出竖版长图。

把「写晨报」拆成三步：**Markdown 解析 → 事实核验 → 图片渲染**。行业词汇、板块结构、配色、标题全部放在 JSON profile 里；本仓库只提供引擎和一个**完全虚构**的示例。

> ⚠️ 本仓库不包含任何真实行业数据、真实行情、真实公司、品牌素材或发布凭证。示例中的机构、品种、数字均为合成占位内容，请勿用于任何真实决策。

---

## 它能做什么

| 能力 | 说明 |
|---|---|
| 📄 Markdown → 卡片 | 从 `## N. 标题` / `### n. 标题` 结构抽取要闻卡，自动截断、按 profile 关键词排序；解析不足时**拒绝覆盖**旧数据 |
| ✅ 事实核验规则 | 把「数值必须带日期/来源/口径」「涨跌幅必须回算」「缺口不得编造」写成可执行检查（`verify` 命令） |
| 🖼️ 竖版长图渲染 | 封面 + 卡片页 + 表格页三类版式；中英混排断行、标点不孤行、表格逐格量宽、涨红跌绿、水印页码、高度预算自检 |
| 🔧 Profile 驱动 | 改 JSON 即可换行业/配色/板块/标题，无需改 Python |
| 🌍 字体自适应 | 自动探测 macOS / Linux / Windows 常见中文字体，缺失时明确报错而非输出豆腐块 |

## 它不做什么

- ❌ 不联网检索、不抓取新闻（由使用方/上层 Agent 负责）
- ❌ 不上传微信公众号/任何平台（发布器需自行实现，本仓库刻意不含凭证相关代码）
- ❌ 不承诺任何特定平台兼容性（见下方「已测试环境」）

---

## 快速开始（约 2 分钟）

```bash
git clone <your-fork-url> daily-industry-briefing
cd daily-industry-briefing
python3 -m venv .venv && source .venv/bin/activate
pip install -e .

# 一条命令渲染内置合成示例，验证安装是否成功
python -m daily_brief selftest
# 输出：_selftest_output/ 下 4 张 PNG
```

无需安装即可用系统 Python 直接跑：

```bash
PYTHONPATH=src python3 -m daily_brief selftest
```

详见 [INSTALL.md](INSTALL.md)。

---

## 目录结构

```
daily-industry-briefing/
├── src/daily_brief/          # 通用引擎（不含任何行业内容）
│   ├── cli.py                # 命令行入口
│   ├── profile.py            # profile / data 加载与校验
│   ├── parse.py              # Markdown -> 卡片 JSON
│   ├── verify.py             # 可执行的事实核验规则
│   ├── text.py               # 断行 / 截断 / 方向判断（纯文本）
│   ├── fonts.py              # 跨平台中文字体探测
│   └── render.py             # 图片渲染内核
├── profiles/example/         # 完全虚构的示例 profile + 数据 + 原始稿
├── tests/                    # 自动化测试
├── scripts/audit_secrets.py  # 敏感信息与 Git 历史审计
├── pyproject.toml
└── INSTALL.md
```

## 工作流

```bash
# 1. 校验 profile
python -m daily_brief check-profile profiles/example/profile.json

# 2. 解析 Markdown 原始稿（可选，输出 JSON 卡片）
python -m daily_brief parse \
  --markdown profiles/example/source.md \
  --profile profiles/example/profile.json

# 3. 核验事实（对结构化 JSON）
python -m daily_brief verify profiles/example/verification_sample.json

# 4. 渲染
python -m daily_brief render \
  --profile profiles/example/profile.json \
  --data profiles/example/brief_data.json \
  --out output/ --date 2026-01-05 --manifest output/manifest.json

# 5. 跑测试
pip install -e '.[dev]' && pytest
```

---

## 如何换成你自己的行业

1. 复制 `profiles/example/` 到 `profiles/your-industry/`
2. 编辑 `profile.json`：`meta.cover_title_lines`、`sections[].title/accent/source_heading`、配色
3. 编辑 `brief_data.json`：填入你自己的内容（**请确保你有权使用这些数据**）
4. 运行 `render --profile profiles/your-industry/profile.json --data ...`

详见 [profiles/example/README.md](profiles/example/README.md) 的字段说明。

---

## 事实核验规则（可单独使用）

```python
from daily_brief.verify import Claim, check_direction, DirectionPair, Report

r = Report()
check_claim(Claim("某指标", 100, "2026-01-04", "来源A", "现货口径"), r)
check_direction(DirectionPair("某指标 日涨跌", 98, 100, "up"), r)
print(r.ok, r.errors)
```

`verify` 子命令接受一个 JSON：`{"claims": [...], "directions": [...], "narrative": [...]}`。

---

## 已测试环境

| 项目 | 状态 |
|---|---|
| macOS + Python 3.13 + Pillow 13 | ✅ 本仓库测试环境，全部测试通过 |
| Python 3.10 / 3.11 / 3.12 | ❓ 未测试（代码使用 3.10+ 语法） |
| Linux / Windows | ❓ 未测试（字体探测有候选路径，但未实测渲染） |
| 其他字体（Noto / 雅黑） | ❓ 未实测，需通过 `DIB_FONT_PATH` 指定后自行验证 |

README 不把上述 ❓ 项声明为「已支持」。如实测通过，欢迎提交 PR 更新本表。

---

## 安全与隐私

- 引擎**不读取**任何用户目录、不访问网络、不写死任何绝对路径（字体候选路径中的系统字体为只读探测）。
- 发布凭证、公众号上传器**刻意不包含**在本仓库。
- 提交前请运行：`python scripts/audit_secrets.py`，它会扫描敏感模式与全部 Git 历史。

## License

MIT — 见 [LICENSE](LICENSE)。

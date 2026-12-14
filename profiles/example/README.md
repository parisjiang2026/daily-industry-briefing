# 示例 Profile 字段说明

本目录所有内容均为**虚构合成数据**，用于演示引擎能力。

## profile.json

| 字段 | 含义 |
|---|---|
| `canvas.width / margin / badge / badge_gap / cover_height` | 画布尺寸与内边距（像素） |
| `palette.*` | 配色。`up/down/flat` 遵循中国习惯：涨红跌绿 |
| `type.*` | 各元素字号 |
| `dates.label` | `zh` 或 `en`，决定报头星期语言 |
| `meta.kicker_template` | 页眉小字模板，可用 `{date}` / `{iso_date}` |
| `meta.cover_title_lines` | 封面三行大标题（最多取前三行） |
| `meta.cover_subtitle_template` | 封面副标题，可用 `{count}` / `{date}` |
| `meta.source_line` | 页脚数据来源行 |
| `meta.footer_note` | 封面底部声明 |
| `parse.*` | Markdown 解析默认值（可被 section 覆盖） |
| `ranking_keywords` | 关键词 -> 权重，用于要闻排序（行业相关词放这里，不放进引擎代码） |
| `sections[]` | 页面列表，顺序即输出顺序 |
| `sections[].kind` | `cover` / `cards`（要闻卡页） / `table`（表格页） |
| `sections[].source_heading` | cards 页对应的 Markdown 二级标题，如 `1. 全球要闻` |
| `sections[].accent` | 该页主题色 `[r,g,b]` |
| `sections[].subtitle_template` | 副标题模板，可用 `{content_date}` |
| `sections[].height_budget` | 高度上限（像素），超出会在 manifest 标 `ok:false` |

## brief_data.json

```
{
  "issue_date": "报头日期",
  "content_date": "内容回溯日期",
  "sections": {
    "<section id>": {
      "cards": [{"title": "...", "body": "..."}],       # cards 页
      "notes": ["判读文字"],                             # 可选
      "groups": [                                        # table 页
        [ "组标题"|null, ["表头"...], [[单元格...]], [列宽比例...] ]
      ]
    }
  }
}
```

表格单元格支持字符串，或 `{"v": "文本", "dir": "up|down|flat"}` 以强制着色方向。

## 规则提示

- 列宽比例之和必须 = 1.0（校验器会检查）
- 组标题与表头请用短文本，避免超出画布宽被裁切
- 每行单元格应在单行内放下：`可用像素宽 = int(1080-2*margin) * 比例 - 16`
- `notes` 为一句判读，不含口径说明等辅助小字（这是从生产经验继承的约束）

## 安全提醒

替换为你自己的数据时，请确保：数据有合法来源、有权使用、且不含任何个人/公司敏感信息。引擎不会替你做这些判断。

---
name: sci-diagram-compiler
description: Source-bound scientific diagram compiler. Use whenever a task asks to draw, redraw, edit or export a scientific figure from supplied material - mechanism/relationship schematics, pathways, experimental flowcharts, or data-driven charts - and needs BOTH an editable vector source (SVG) and print-ready PDF/PNG. Triggers 科研示意图, 机制图, 信号通路图, 流程图, 柱状图, 折线图, figure, diagram, schematic, editable figure. Every entity and number in the figure is traced back to the source material before export.
---

# 科研示意图编译器

把「来源材料 → 可编辑矢量图 → 合规导出件」做成一条确定性流水线。模型只做一件需要判断的事：**从材料里抽出实体、关系和数据，写成一份 `diagram_spec.json`**；布局、绘制、导出、自检全部由脚本完成，同一份规格每次渲染结果一致。

产出恒定为：`figure.svg`（文字仍是 `<text>`，可在 Illustrator/Inkscape/Figma 改字改色）、`figure.pdf`（TrueType 子集嵌入，Arial/Noto 可替换，文字可选）、`figure.png`（400 dpi 预览）。

## 何时用

- 任务书给了一段文字、一张表、一份 PDF，要求画机制图/通路图/流程图/分组柱状图，并交付"可编辑源文件 + 导出件"。
- 已有图稿需要按新材料改：改标签、改箭头类型、改数据后重绘。
- 需要证明"图上的每个分子、每个数值都来自材料"，而不是看起来像那么回事。

不适用：纯统计计算与统计检验、海报版式与艺术插画、论文正文写作。

## 三条命令（默认路径）

```bash
SKILL_DIR="/skills/weekly-skill"
[ -f "$SKILL_DIR/resources/render.py" ] || SKILL_DIR="$(cd "$(dirname "$(find /skills /app -maxdepth 5 -name render.py 2>/dev/null | head -1)")/.." && pwd)"
S="$SKILL_DIR/resources"

# 1. 读真实输入：产出 work/inputs.json、work/materials.json、work/TASK_PLAN.md
python3 "$S/scan_inputs.py" --input /input --work /app/work

# 2. 写 /app/work/diagram_spec.json（模型唯一的产出），然后渲染 + 自检
python3 "$S/render.py" --spec /app/work/diagram_spec.json --out /app/output \
        --work /app/work --materials /app/work/materials.json --input /input

# 3. 绑定官方合同字段、生成报告与 result.json
python3 "$S/finalize.py" --case /input/case.json --output /app/output --work /app/work
```

`render.py` 退出码：`0` 全部阻断项通过；`2` 有阻断项未过（按 `checks.json` 修规格后重跑）；`3` 无法绘制（走兜底）。

## Step 1：写 `diagram_spec.json`

先读 `work/TASK_PLAN.md` 和 `work/materials.json`（里面有材料原文）。**规格里的每个标签都从材料原文照抄**，不要翻译、不要补全、不要写同义词——溯源检查是字符串级比对。

最小骨架（关系/机制图）：

```json
{
  "figure_type": "relationship",
  "title": "图题（可省）",
  "width_mm": 170,
  "groups":  [{"id": "cyto", "label": "细胞质", "order": 1}],
  "nodes":   [{"id": "traf2", "label": "TRAF2", "kind": "protein", "group": "cyto",
               "source": {"file": "material.md", "locator": "第 1 段", "quote": "招募衔接蛋白 TRAF2"}}],
  "edges":   [{"from": "traf2", "to": "ikk", "type": "activation", "label": "激活",
               "source": {"file": "material.md", "locator": "第 1 段", "quote": "激活 IKK 复合体"}}],
  "annotations": [{"text": "10 ng/mL，6 h", "source": {"file": "material.md", "locator": "第 1 段",
                   "quote": "10 ng/mL，处理 6 h"}}]
}
```

字段要点：

| 字段 | 取值 | 说明 |
|---|---|---|
| `figure_type` | `relationship` / `flow` / `chart` | 不给则按内容推断 |
| `nodes[].kind` | `protein` `gene` `complex` `cell` `stimulus` `molecule` `process` `decision` `start` `end` `data` `note` | 决定配色与形状语义 |
| `nodes[].shape` | `rounded` `rect` `ellipse` `diamond` `hexagon` | 判断节点用 `diamond`，起止用 `rounded` |
| `groups[].order` | 整数 | 分区的**生物学层次**，自上而下排列；同一分的实体合成横向条带 |
| `edges[].type` | `activation` `inhibition` `binding` `modification` `translocation` `sequence` `yes` `no` `association` | `inhibition` 画 T 形端，`binding` 画点，方向即 `from→to` |
| `source` | `{file, locator, quote}` | `quote` 必须是材料原文片段，供逐字核对 |

三条硬规则，违反会被自检拦下：

1. **抑制不得写成激活**：材料说"抑制/阻断/去泛素化/负反馈"一律用 `inhibition`；`from` 是**施加抑制的一方**（A20 抑制 TRAF2 → `from: A20, to: TRAF2`）。
2. **实体与数值照抄**：`IL-99`、`500 ng/mL`、`24 h` 这类材料里没有的内容会被 `entities_grounded` / `numbers_grounded` 拦下——这是评审最看重的"编造"项。
3. **分区要成条带**：给了 `groups` 且每个节点都有 `group` 时，图会画成横向分区带；不给分区则画成纯分层流程图。

画布宽度：**写了 `width_mm` 就严格按该宽度出图**（单栏 85、双栏 170 这类硬性投稿要求不能被执行器私自改掉）；完全没写宽度时才按内容自动收紧（下限 80 mm）。`chart.baseline` 可覆盖柱图基线，但只在有正当理由时用——截断纵轴会夸大差异。

图型变体：

- **流程图**：`figure_type: "flow"`，判断节点 `shape: "diamond"`，分支边 `type: "yes"/"no"` 并写 `label`（"合格"/"不合格"）。
- **图表**：`figure_type: "chart"`，只要 `chart` 块，不写节点：

```json
{"figure_type": "chart",
 "chart": {"type": "bar", "data": "viability.csv", "x": "condition", "y": "viability_pct",
           "group": "drug", "error": "sd", "xlabel": "Time", "ylabel": "Cell viability",
           "units": "%"}}
```

图表的分组、类别、图例项全部从数据文件读取：`group` 列有几种取值，图例就是几项，不可能与数据不一致。柱状图纵轴强制从 0 起（可用 `chart.baseline` 覆盖），避免截断轴夸大差异。

## Step 2：看 `checks.json`，只修阻断项

`render.py` 输出 `summary.blocking_failures`。逐条处置：

| 阻断项 | 修法 |
|---|---|
| `entities_grounded` | 标签改回材料原文，或删掉材料没有的实体 |
| `numbers_grounded` | 数值改回材料原文；材料没写就删掉该数值 |
| `legend_matches_data` | 检查 `chart.x/y/group` 是否指向真实列名 |
| `edges_resolve` | 边的 `from/to` 必须是已声明的节点 `id` |
| `text_fits` / `no_node_overlap` | 缩短标签，或给节点加 `max_width` 让文字换行 |
| `edges_clear_nodes` | 连线穿过了无关实体框：给相关节点加 `group` 拉开层次，或调整边的方向（把抑制边写成 `from: 抑制方`） |
| `edge_labels_clear_nodes` | 关系标签比两个框之间的空隙还宽：缩短 `label`，或给节点加 `max_width` |
| `annotations_drawn` | 声明了标注却没上屏：确认 `annotations[].text` 非空、且渲染器不是降级到只出标题的旧通道 |
| `svg_text_editable` / `pdf_valid` | 说明渲染器降级，见下方兜底 |

`summary.advisories` 不阻断，但要老实写进 `uncertainty`（`finalize.py` 会自动带过去）。**最多修两轮**，然后交付——预算比完美更值钱。

## Step 3：交付与诚实边界

`finalize.py` 会把 `case.json` 的 `output_contract` 字段按语义绑定到真实产物（`editable_source`→SVG、`export_pdf`→PDF、`evidence_map`→来源对照表…），并生成 `REPORT.md`、`EVIDENCE.md`、`MANIFEST.json`。

- 字段绑定不上就留空并列入 `unresolved_contract_fields`，状态降为 `partial`——**绝不填占位符冒充完成**。
- 只有全部阻断项通过且合同字段落实，`status` 才是 `complete`。

## 兜底：渲染全崩时

若 `render.py` 返回 3，或环境里 matplotlib 与 SVG 通道都不可用：

```bash
cat > /app/output/result.json <<'EOF'
{"schema_version":"1.0","case_id":"<从 case.json 抄>","status":"unable",
 "status_reason":"绘图工具链不可用：<具体报错>","task_complete":false,
 "editable_source":null,"exports":{},"evidence_map":[],
 "uncertainty":["未生成图稿；未编造任何实体或数值"]}
EOF
```

宁可交一份说明清楚的 `unable`，也不要交一张看起来像图但实体是编的图。

## 环境与降级

| 依赖 | 用途 | 缺失时 |
|---|---|---|
| matplotlib ≥3.5 | SVG/PDF/PNG 三格式一次产出，文字保持可编辑 | 自动退化为纯 Python SVG 通道（无 PDF/PNG），`degraded` 置真并写入 `uncertainty` |
| fontTools | 校验字体是否真的覆盖图中字符 | 无则按字形名选字体，`coverage_unverified` |
| 中文字体 | 中文标签不变方框 | 自动发现 Noto Sans CJK / 思源 / 文泉驿 / msyh；找不到则明确披露 `missing_cjk_font` |
| PyMuPDF | 验证 PDF 文字可提取 | 无则跳过该项，其余检查照旧 |

可用 `DIAG_FONT=/path/to/font.ttc` 指定字体；`--only-svg` 只出矢量源；`--dpi 600` 提高位图分辨率。

## 预算纪律

一次完整出图约 3 次脚本调用 + 1～2 轮修正，脚本本身 < 10 秒，不占用模型请求。建议：读材料 1 次 → 写规格 1 次 → 渲染 1 次 → 修正 ≤2 次 → 交付 1 次，全程 ≤8 次请求，留足余量给三个案例。

# sci-diagram-compiler — 科研示意图编译器

把「来源材料 → 可编辑矢量图 → 合规导出件」做成一条可重放的流水线。模型只做一件需要判断的事：
从材料里抽出实体、关系和数据，写成 `diagram_spec.json`。布局、绘制、导出、溯源核对、合规检查
全部由确定性脚本完成——同一份规格每次渲染得到同一个图。

- 版本：1.2.0（`resources/diaglib/__init__.py` 中的 `__version__` 为准）
- 许可：随作品仓库一起提供，可自由复用与改动
- 适用图型：机制/通路示意图、结构关系图、实验流程图、数据驱动图表（分组柱状、折线）

## 它解决什么

现成 Agent 画科研图时的失败形态高度集中，而这份实现逐条做了拦截：

| 失败形态 | 本实现的处置 |
|---|---|
| 把机制图当配图生成，实体凭印象编 | 规格里每个实体/数值必须带 `source.quote`，`entities_grounded`、`numbers_grounded` 逐字比对材料，编造的基因名与浓度直接阻断 |
| 抑制画成激活、上下游颠倒 | `edges[].type` 区分 `activation`/`inhibition`，抑制画 T 形端；方向由 `from→to` 显式声明，不从文字猜 |
| 包含关系画成并列 | `groups[].order` 决定分区层次，每个分区占连续层区间，画成横向条带而不是互相叠压的包围盒 |
| 图例与数据表对不上 | 图例由**实际绘制**的符号与**实际读到的数据列**派生，声明的图例只决定排序与文案，不可能与图不一致 |
| 只交位图，文字不可选、图层不可拆 | SVG 用 `<text>` 而非轮廓（`svg.fonttype=none`），PDF 嵌入 TrueType 子集（`pdf.fonttype=42`），节点/边带 `data-entity`、`data-relation` |
| 导出不合规 | 画布宽度、dpi、字体覆盖、PDF 字体嵌入、PNG 有效性与文字可选性都进检查表 |

## 安装

本 Skill 是一个纯文本资源包，无构建步骤。

```bash
# 平台评测时由组织方安装到 /skills/weekly-skill；手工使用时放到任意目录即可
cp -r diagram-skill /path/to/skills/sci-diagram-compiler
python3 /path/to/skills/sci-diagram-compiler/resources/selftest.py
```

依赖（都可缺，缺了自动降级并在结果里披露，不会假装成功）：

| 依赖 | 用途 | 缺失时 |
|---|---|---|
| Python ≥ 3.8 | 运行三个脚本 | 必需 |
| matplotlib ≥ 3.5 | 一次产出 SVG/PDF/PNG，文字保持可编辑 | 退化为零依赖 SVG 通道（无 PDF/PNG），`degraded=true` 写入 `uncertainty` |
| fontTools | 用 `getBestCmap()` 证明字体**真的有**这些字的字形 | 按字体名猜，标记 `coverage_unverified` |
| 中文字体（Noto Sans CJK / 思源 / 文泉驿 / msyh 任一） | 中文标签不变方框 | 明确披露 `missing_cjk_font`，不静默出方框 |
| PyMuPDF | 验证 PDF 里的文字可被提取 | 跳过该项，其余检查照旧 |

装字体举例：`apt-get install fonts-noto-cjk`，或把 `NotoSansSC-VF.ttf` 放到系统字体目录；
也可用环境变量 `DIAG_FONT=/path/to/font.ttf` 直接指定。

## 用法

三条命令，标准路径见 `SKILL.md`。最小可跑步骤：

```bash
S=<skill 目录>/resources

# 1. 读真实输入（不猜、不预置答案）
python3 "$S/scan_inputs.py" --input ./input --work ./work

# 2. 写 ./work/diagram_spec.json（模型唯一的产出），然后渲染 + 自检
python3 "$S/render.py" --spec ./work/diagram_spec.json --out ./out \
        --work ./work --materials ./work/materials.json --input ./input

# 3. 把官方 output_contract 字段绑定到真实产物，出 REPORT/EVIDENCE/MANIFEST/result.json
python3 "$S/finalize.py" --case ./input/case.json --output ./out --work ./work
```

退出码：`0` 阻断项全过；`2` 有阻断项未过（看 `work/checks.json` 的 `summary.blocking_failures`，
改规格后重跑）；`3` 无法绘制（按 `SKILL.md` 的兜底写一份诚实的 `unable`）。

### 输入

- `--input`：含 `case.json`（`case_id` + `output_contract`）、`task.md`，以及材料
  （`.md`/`.txt`/`.csv`/`.json`/`.pdf`，PDF 用 PyMuPDF 抽文本）。
- `--spec`：`diagram_spec.json`，字段表见 `SKILL.md`。
- `--work`：中间产物目录（`inputs.json`、`materials.json`、`TASK_PLAN.md`、`checks.json`、`emit_report.json`）。

### 输出

| 文件 | 内容 |
|---|---|
| `figure.svg` | 可编辑矢量源，文字是 `<text>`/`<tspan>`，节点带 `data-entity`/`data-kind`，边带 `data-from`/`data-to`/`data-relation` |
| `figure.pdf` | 印刷件，TrueType 子集嵌入，文字可选中 |
| `figure.png` | 预览位图，默认 400 dpi |
| `result.json` | `case_id`、`status`、合同字段、`entity_relation_table`、`chart_binding`、`legend`、`evidence_map`、`checks`、`uncertainty`、`provenance` |
| `REPORT.md` / `EVIDENCE.md` / `MANIFEST.json` | 人读的运行报告、逐元素溯源表、产物清单与 sha256 |
| `work/spec.normalized.json` | 归一化后的规格（与实际绘制一致的那一份） |

## 方法

1. **抽取**：`scan_inputs.py` 把材料原文、任务书要求、case 合同读进 `work/`，并生成 `TASK_PLAN.md`
   列出任务书里对图面的硬性要求（尺寸、图例、子图编号等）。
2. **规格**：模型写 `diagram_spec.json`——实体（id/label/kind/group/source）、关系
   （from/to/type/label/source）、数值标注、图表绑定、样式。`spec.normalize()` 对任何类型错误都不抛异常，
   逐项记 `notes` 并在 `provenance.spec_repairs` 披露。
3. **布局**（`diaglib/layout.py`）：longest-path 分层 + 回边切断 → 重心排序降交叉 → 端口按使用次数分散
   → 分区按连续层区间画横向条带。反馈边与「直连会被遮挡」的边走右侧预留通道，必要时先下到层间空隙再横推，
   避免引导线穿框。标签位置按路径长度取点，同层标签自动撑开层内间距。
4. **绘制**（`diaglib/mplout.py` / `svgout.py`）：一次渲染产出三格式；渲染后**实测**每个文本 artist 的
   `get_window_extent` 反算是否越出节点框，而不是靠字宽估算。
5. **校验**（`diaglib/validate.py`）：语义、几何、导出三组共 24 项检查，分成 17 项阻断与 7 项提示；
   阻断项未过则 `status=partial` 并列出 `blocking_failures`。
6. **合同绑定**（`finalize.py`）：把 `output_contract` 的字段名按语义映射到真实产物，
   绑定不上就留空并进 `unresolved_contract_fields`，**绝不填占位符**。

## 检查表

阻断项（任一不过 → `partial`，共 17 项）：`spec_loaded`、`edges_resolve`、`entities_grounded`、
`numbers_grounded`、`legend_matches_draw`、`legend_matches_data`、`chart_data_read`、`no_node_overlap`、
`text_fits`、`in_canvas`、`edges_clear_nodes`、`edge_labels_clear_nodes`、`svg_text_editable`、
`annotations_drawn`、`pdf_valid`、`pdf_fonts_embedded`、`png_valid`。

提示项（进 `uncertainty`，不阻断，共 7 项）：`source_quotes_found`、`sources_declared`、`layout_crossings`、
`svg_structure_ids`、`svg_layers`、`pdf_text_selectable`、`chart_axes_labelled`。其中 `source_quotes_found`
与 `sources_declared` 是「有来源但定位不够精确」的轻微告警，缺来源本身不会因此放过。

## 限制与边界

- **不做**统计计算与统计检验：图表只按数据文件里的值绘制，不做显著性分析、不做拟合。
  数据表缺列时出的是「通知图」并置 `degraded`，不会凭空插值。
- **不做**海报版式、艺术插画、图像美化。
- 布局是确定性的启发式，不是最优解：极大图（>40 节点）交叉会变多，`layout_crossings` 会提示，
  但不会自动改写你的层级声明。
- 中文排版依赖本机字体；字体缺失时如实报 `missing_cjk_font` 而不是偷偷出方框。
- 没有网络与模型调用：所有判断来自你写的规格和材料原文，脚本全程离线。

## 自查

```bash
python3 resources/selftest.py          # 12 项端到端断言，真跑三个图型 + 5 个对抗输入
python3 resources/selftest.py --keep   # 保留临时工作区以便看产物
```

装没装 matplotlib 都能跑：缺依赖时自动收窄断言（只验 SVG），并在首行声明
`backend: dependency-free SVG emitter only`，不会把降级结果报成通过。真实运行记录见 `TEST_RESULTS.md`。

## 文件清单

```
SKILL.md                     触发条件、规格字段表、硬规则、阻断项修法、兜底模板、预算纪律
README.md                    本文件：安装、用法、方法、检查表、边界
TEST_RESULTS.md              自检与示例的真实运行记录（含环境与版本）
GITHUB_URL.txt               作品公开链接
resources/scan_inputs.py     读 /input → work/inputs.json、materials.json、TASK_PLAN.md
resources/render.py          规格 → 布局 → 绘制 → 校验，写 checks.json / emit_report.json
resources/finalize.py        绑定 output_contract → result.json / REPORT.md / EVIDENCE.md / MANIFEST.json
resources/selftest.py        随包自检（12 项断言）
resources/diaglib/           纯 Python 库：geom / spec / layout / fonts / mplout / svgout / chart / validate
examples/minimal_example.md  一组完整输入 + 调用方式 + 已标注为示例的输出
```

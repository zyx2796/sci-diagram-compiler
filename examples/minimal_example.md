# 最小调用示例（示意，不是正式案例结果）

一组完整可跑的输入 + 调用方式 + 实际输出。**这里的输出是示例，用来说明接口与完整流程，不是平台固定案例的结果。**

场景：材料里只有一段话，要求画一张 Wnt/β-catenin 通路机制图，并交付可编辑源文件与导出件。

## 1. 输入（3 个文件 + 1 份规格）

`input/material.md`：

```markdown
# 材料：Wnt/β-catenin 通路

Wnt3a 结合 Frizzled 受体，使 β-catenin 在胞质积累并入核，激活 c-Myc 转录。Axin 可促进 β-catenin 降解，抑制该通路。
```

`input/task.md`：

```markdown
# 任务：画一张 Wnt/β-catenin 通路机制图，交付可编辑 SVG 与 PDF/PNG
```

`input/case.json`：

```json
{"case_id": "minimal-demo",
 "output_contract": {"fields": ["editable_source", "export_pdf", "export_png", "evidence_map"]}}
```

`work/diagram_spec.json`（唯一需要模型判断的东西；每个标签与每个 quote 都从材料原文照抄）：

```json
{
  "figure_type": "relationship",
  "title": "Wnt/β-catenin 通路",
  "width_mm": 120,
  "nodes": [
    {"id": "wnt3a", "label": "Wnt3a", "kind": "stimulus",
     "source": {"file": "material.md", "locator": "p1", "quote": "Wnt3a 结合 Frizzled 受体"}},
    {"id": "fzd", "label": "Frizzled 受体", "kind": "protein",
     "source": {"file": "material.md", "locator": "p1", "quote": "Wnt3a 结合 Frizzled 受体"}},
    {"id": "bc", "label": "β-catenin", "kind": "protein",
     "source": {"file": "material.md", "locator": "p1", "quote": "β-catenin 在胞质积累"}},
    {"id": "cmyc", "label": "c-Myc", "kind": "gene",
     "source": {"file": "material.md", "locator": "p1", "quote": "激活 c-Myc 转录"}},
    {"id": "axin", "label": "Axin", "kind": "protein",
     "source": {"file": "material.md", "locator": "p1", "quote": "Axin 可促进 β-catenin 降解"}}
  ],
  "edges": [
    {"from": "wnt3a", "to": "fzd", "type": "binding", "label": "结合",
     "source": {"file": "material.md", "locator": "p1", "quote": "Wnt3a 结合 Frizzled 受体"}},
    {"from": "fzd", "to": "bc", "type": "activation", "label": "稳定积累",
     "source": {"file": "material.md", "locator": "p1", "quote": "β-catenin 在胞质积累并入核"}},
    {"from": "bc", "to": "cmyc", "type": "activation", "label": "转录",
     "source": {"file": "material.md", "locator": "p1", "quote": "激活 c-Myc 转录"}},
    {"from": "axin", "to": "bc", "type": "inhibition", "label": "降解",
     "source": {"file": "material.md", "locator": "p1", "quote": "Axin 可促进 β-catenin 降解"}}
  ]
}
```

注意这条抑制边写的是 `from: axin, to: bc`——**抑制方在前**。写成 `from: bc, to: axin` 图就画反了，
`legend_matches_draw` 不会拦（图例本身仍一致），但关系语义错，属于评审最在意的「上下游颠倒」。

## 2. 调用

```bash
S=<skill 目录>/resources

python3 "$S/scan_inputs.py" --input ./input --work ./work
python3 "$S/render.py" --spec ./work/diagram_spec.json --out ./out \
        --work ./work --materials ./work/materials.json --input ./input
python3 "$S/finalize.py" --case ./input/case.json --output ./out --work ./work
```

`render.py` 这一步同时完成布局、绘制与自检；它把 `checks.json`、`emit_report.json`、
`spec.normalized.json` 写进 `--work`，把 `figure.svg/pdf/png` 写进 `--out`。

## 3. 输出（示例，实测值）

`finalize.py` 的标准输出：

```json
{
  "status": "complete",
  "task_complete": true,
  "contract_complete": true,
  "unresolved_contract_fields": [],
  "blocking_failures": [],
  "result": ".../out/result.json"
}
```

`out/` 目录：

```
figure.svg    11.4 KB   13 个 <text> 元素，0 个 <image>，节点带 data-entity
figure.pdf    24.3 KB   4 个 TrueType 子集字体流（/FontFile2），文字可选中
figure.png    78.6 KB   1889 × 1391 px @400 dpi（= 120 × 88 mm）
result.json             合同字段全部落实，21 项检查全过
REPORT.md               人读报告：21 项验收自查逐条列出
EVIDENCE.md             9 个元素（5 实体 + 4 关系）的逐条溯源表
MANIFEST.json           产物清单与 sha256
```

`result.json` 的关键片段：

```json
{
  "case_id": "minimal-demo",
  "status": "complete",
  "entity_relation_table": {
    "entities": [{"id": "axin", "label": "Axin", "kind": "protein",
                  "source": {"file": "material.md", "locator": "p1",
                             "quote": "Axin 可促进 β-catenin 降解"}}],
    "relations": [{"from": "axin", "to": "bc", "type": "inhibition", "label": "降解"}]
  },
  "legend": [{"kind": "activation", "label": "Activation"},
             {"kind": "binding", "label": "Binding / interaction"},
             {"kind": "inhibition", "label": "Inhibition"}],
  "provenance": {"version": "1.2.0", "renderer": "matplotlib",
                 "dpi": 400, "canvas_pt": [340.16, 250.44]},
  "coverage": {"nodes": 5, "edges": 4, "sourced_nodes": 5, "sourced_edges": 4}
}
```

图面实际效果：`Axin` 与 `Wnt3a` 同层在顶排，抑制边从 Axin 底部进入层间空隙、沿右侧预留通道下到
`β-catenin` 右缘，末端是橙色 T 形端（不是箭头）；`β-catenin` 到 `c-Myc` 是蓝色激活箭头。图例由实际
绘制出的三种符号派生，共 3 项，与图一一对应。

## 4. 改动后会怎样

实测：把 `Axin` 节点和那条抑制边从规格里删掉，重跑 `render.py`，图例自动从 3 项变成
`["Binding / interaction", "Activation"]` 两项，T 形端随之消失，`legend_matches_draw` 仍然通过，
21 项检查无新增失败——图例不可能与图脱节，因为它不是手写的，而是从**实际绘制的符号**派生。

图表同理：`group` 列有几种取值，图例就是几项；改数据文件里的值，图跟着变，不需要改规格。

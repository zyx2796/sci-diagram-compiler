# 运行记录（自查证据）

本文件记录的是**随包自检**（`resources/selftest.py`）与最小示例的真实运行结果，用来证明这套脚本
在本机确实跑得通、断言确实在验东西。

- 这些是**合成自查用例**，不是平台固定的 3 个正式案例，也不冒充正式案例结果。
- 平台正式案例由组织方在评测容器里注入，本人没有、也无法预先拿到。
- 下面每条 PASS 都来自真实子进程运行（`scan_inputs.py → render.py → finalize.py`），断言读的是
  磁盘上真实产出的文件，没有任何 mock。

## 环境

| 项 | 值 |
|---|---|
| 运行时间 | 2026-12-05 |
| 系统 | Windows（win32），工作区 `C:\Users\27961\WorkBuddy\2026-12-03-00-39-42` |
| 解释器 A（完整后端） | CPython 3.13.14 |
| 解释器 B（无第三方依赖） | CPython 3.13.12 |
| matplotlib | 3.11.2 |
| fontTools | 4.69.1 |
| 解析到的中文字体 | `C:\Windows\Fonts\NotoSansSC-VF.ttf`（Noto Sans SC，`getBestCmap()` 验证覆盖，`verified=true`） |
| 默认位图 dpi | 400 |

## 自检 A：完整后端（matplotlib 可用）

```
$ python resources/selftest.py
backend: matplotlib (SVG+PDF+PNG)
  PASS  mechanism: complete, 8 labels as <text>, fonts embedded
  PASS  mechanism: inhibition edge kept as inhibition
  PASS  mechanism: legend derived from drawn glyphs
  PASS  mechanism: compartment bands present
  PASS  chart: legend equals the two data series exactly
  PASS  chart: 6 data rows bound, per-series values copied not interpolated
  PASS  flow: yes/no branches preserved
  PASS  adversarial: fabricated entity AND fabricated number both blocked
  PASS  adversarial: scrambled field types coerced, no traceback
  PASS  adversarial: empty spec returns 'unable' (rc 3), not a crash
  PASS  adversarial: missing column still ships a labelled notice figure
  PASS  contract: unknown field -> partial + explicit unresolved list

ALL 12 SELF-TESTS PASSED
```

退出码 0。断言覆盖的内容：

| # | 断言 | 实际验的是什么 |
|---|---|---|
| 1 | `complete`、8 个标签是 `<text>`、PDF 有 `/FontFile2` | 三格式都出、文字没被轮廓化、字体真嵌入 |
| 2 | `relations` 里 `inhibition` 计数为 1 | 抑制边没被画成激活（评审最在意的语义错） |
| 3 | `legend` 非空 | 图例由实际绘制符号派生，不靠手写 |
| 4 | `spec.normalized.json` 有 `groups` | 分区保留下来并画成条带 |
| 5 | `legend == ["control","drug"]` | 图例项与数据文件的 `group` 列取值逐项相等 |
| 6 | `rows == 6`、两系列名与数值逐个对齐 | 数值照抄数据表，没有插值、没有漏行 |
| 7 | `relations` 含 `yes` 与 `no` | 判断节点的两个分支都保留 |
| 8 | 编造 `IL-99` + `500 ng/mL 24 h` → rc 2，`entities_grounded` 与 `numbers_grounded` 同时失败 | 编造实体与编造数值各自被拦，不会只拦一个 |
| 9 | 字段类型全错（`groups: "c"`、`nodes: ["TNF-α"]`）→ rc 0 且 stderr 无 `Traceback` | 强类型输入不崩，逐项记 `notes` 后继续 |
| 10 | `{}` 空规格 → rc 3，`status == "unable"` | 没料可画时诚实报 unable，不画空图 |
| 11 | 列名写错（`x: "dose"`）→ rc 2，仍产出 svg/pdf/png | 数据不可读时出带说明的通知图，而不是空白页 |
| 12 | 合同字段 `zzz_unknown` → `partial` + `unresolved_contract_fields` 精确等于该字段 | 落实不了的字段显式列出，不填占位符 |

## 自检 B：无第三方依赖（纯 SVG 兜底）

```
$ python3 resources/selftest.py
backend: dependency-free SVG emitter only; PDF/PNG assertions relaxed, install matplotlib for the full run
  ... 同样 12 条 PASS ...
ALL 12 SELF-TESTS PASSED
```

退出码 0。此时：

- `provenance.renderer` 变成 `diaglib-svg` / `diaglib-svg-chart`，`degraded=true`，
  `uncertainty` 里写明「仅交付 SVG；PDF/PNG 未生成」。
- `export_pdf`、`export_png` 两个合同字段落空 → `status` 降为 `partial`，`unresolved_contract_fields`
  列出它们——**不会把缺少导出件报成 complete**。
- 自检据此收窄断言（只验 SVG 的文字可编辑性与结构 id），并在首行声明 backend，避免把降级跑成假通过。

## 最小示例（examples/minimal_example.md 的真实运行）

```bash
python3 resources/scan_inputs.py --input ./input --work ./work
python3 resources/render.py --spec ./work/diagram_spec.json --out ./out \
        --work ./work --materials ./work/materials.json --input ./input
python3 resources/finalize.py --case ./input/case.json --output ./out --work ./work
```

结果：

```
{"status": "complete", "task_complete": true, "contract_complete": true,
 "unresolved_contract_fields": [], "blocking_failures": []}
```

产物实测：`figure.svg` 11.4 KB / 13 个 `<text>` / 0 个 `<image>`；`figure.pdf` 24.3 KB / 4 个
TrueType 子集字体流；`figure.png` 1889×1391 px @400 dpi（= 120 × 88 mm）；21 项检查全过。

bug 修复记录（都由图面目视复核或断言暴露，已改）：

| 现象 | 原因 | 处置 |
|---|---|---|
| 抑制边横穿同层的无关方框 | 右侧通道的入口段直接横推到通道，没检查同层邻居 | 加 `_run_hits` 探测，被挡则先下到层间空隙再横推（`gap-channelled`） |
| 引导线穿框只算提示，图仍是 complete | `edges_clear_nodes` 的 `blocking=False` | 改为阻断项：读者分不清箭头属于哪个框，是硬伤 |
| 声明的 `width_mm: 170` 被改成 80 mm | 宽度自适应无条件生效 | 只有「从未声明宽度」时才收紧；声明了就严格按该宽度出图 |
| 无 matplotlib 时正文用了显示字体 `AGENCYB` | 缺 matplotlib 的字体清单时，目录遍历按文件名排序取首个 | 目录遍历里优先正文字体族（DejaVu/Arial/Helvetica…），显示字体降到最后 |
| PDF 未嵌字体却不算失败 | `pdf_fonts_embedded` 是提示项 | 改为阻断项（期刊常见硬性要求） |
| `result.json` 里数据绑定只有合同字段名可查 | 只按合同字段映射 | 像 `entity_relation_table` 一样原生暴露 `chart_binding` |
| 声明的标注 `10 ng/mL, 6 h` 根本没画进图 | `annotations` 只被归一化、从未被绘制 | 排成脚注块画进图面，并加 `annotations_drawn` 阻断项（声明了就必须上屏） |
| 无分区的图把 A20 排到最顶层，读成上游刺激 | 抑制剂同层规则只在分区模式下生效 | 提到全局分层：无入边、只有一条抑制边的实体放到靶点同层 |
| 关系标签 `deubiquitinates` 被方框截断 | 层内间距按字宽表估算，长拉丁词偏窄 | 估算乘 1.3 安全系数；渲染后实测每个标签包围盒，压框即 `edge_labels_clear_nodes` 阻断 |
| 注释块紧贴分区虚线边框 | 预留间距只有 8pt | 放宽到 13pt |

## 如何复现

```bash
python3 resources/selftest.py          # 约 10 秒；--keep 保留临时工作区
```

断言失败时脚本会打印失败断言与被保留的工作区路径，可直接进去看 `checks.json`、`result.json` 与图稿。

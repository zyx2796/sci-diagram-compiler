#!/usr/bin/env python3
"""Step 1: read the actual inputs.

Produces work/materials.json (concatenated readable text, for grounding checks)
and work/inputs.json (files, case id, output contract). Nothing is assumed from
file names: a PDF is opened and extracted, a CSV is parsed, a .txt is read.

    python3 inspect.py --input /input --work /app/work
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from diaglib import spec as spec_mod
from diaglib import validate as val


def list_files(root):
    out = []
    for base, _dirs, files in os.walk(root):
        for name in sorted(files):
            path = os.path.join(base, name)
            try:
                size = os.path.getsize(path)
            except OSError:
                size = 0
            out.append({"path": path, "rel": os.path.relpath(path, root),
                        "bytes": size, "ext": os.path.splitext(name)[1].lower()})
    return sorted(out, key=lambda f: f["rel"])


def read_contract(case):
    contract = case.get("output_contract") or case.get("contract") or {}
    fields = []
    if isinstance(contract, dict):
        if isinstance(contract.get("fields"), list):
            fields = [str(f) for f in contract["fields"]]
        elif isinstance(contract.get("properties"), dict):
            fields = list(contract["properties"].keys())
        elif contract:
            fields = list(contract.keys())
    elif isinstance(contract, list):
        fields = [str(f) for f in contract]
    types = {}
    if isinstance(contract, dict) and isinstance(contract.get("properties"), dict):
        for name, meta in contract["properties"].items():
            if isinstance(meta, dict):
                types[name] = str(meta.get("type") or "")
    return {"fields": fields, "types": types, "raw": contract}


TASK_HINTS = (
    ("editable", "交付可继续编辑的源文件（SVG/PPTX 等），不能只有位图"),
    ("svg", "源文件格式要求含 SVG"),
    ("pdf", "导出件含 PDF"),
    ("png", "导出件含 PNG"),
    ("legend", "图例需与数据/分类一致"),
    ("axis", "坐标轴、单位、刻度需正确"),
    ("source", "关键元素需标注来源与版本"),
    ("compile", "可能要求可编译/可打开校验"),
    ("中文", "若任务为中文，图内标签应与材料语言一致"),
)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", default="/input")
    ap.add_argument("--work", default="/app/work")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    os.makedirs(args.work, exist_ok=True)
    files = list_files(args.input) if os.path.isdir(args.input) else []

    case_path = None
    for f in files:
        if f["rel"].lower() in ("case.json", "input/case.json") or f["rel"].endswith("case.json"):
            case_path = f["path"]
            break
    case = spec_mod.load_soft(case_path) if case_path else {}
    if not isinstance(case, dict):
        case = {}

    task_path = None
    for f in files:
        if f["rel"].lower().endswith("task.md"):
            task_path = f["path"]
            break
    task_text = ""
    if task_path and os.path.isfile(task_path):
        task_text = open(task_path, "r", encoding="utf-8-sig", errors="replace").read()

    # case.json holds the grader's contract, not science. Excluding it keeps the
    # grounding check honest: an entity may not be "found in the material" just
    # because a field name happens to contain that word.
    material_paths = [f["path"] for f in files
                      if f["ext"] in (".md", ".txt", ".json", ".csv", ".tsv", ".yaml",
                                      ".yml", ".pdf", ".tex", ".bib", ".ris", ".svg")
                      and os.path.abspath(f["path"]) != os.path.abspath(case_path or "")]
    materials = val.load_materials(material_paths)

    contract = read_contract(case)
    case_id = str(case.get("case_id") or case.get("id") or "")

    hints = [label for key, label in TASK_HINTS if key in (task_text or "").lower()]

    payload = {
        "input_root": os.path.abspath(args.input),
        "files": files,
        "case_path": case_path,
        "case_id": case_id,
        "output_contract": contract,
        "task_path": task_path,
        "task_excerpt": (task_text or "")[:2000],
        "task_hints": hints,
        "materials": materials,
    }
    with open(os.path.join(args.work, "inputs.json"), "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(args.work, "materials.json"), "w", encoding="utf-8") as fh:
        json.dump({"texts": materials["texts"], "missing": materials["missing"],
                   "chars": materials["chars"], "files": materials["files"]},
                  fh, ensure_ascii=False, indent=2)

    plan = ["# 出图作业单", ""]
    plan.append("## 输入文件")
    for f in files:
        plan.append("- `%s`（%d B）" % (f["rel"], f["bytes"]))
    plan.append("")
    plan.append("## 输出合同（必须逐字段落实）")
    if contract["fields"]:
        for name in contract["fields"]:
            plan.append("- `%s`%s" % (name, "  (%s)" % contract["types"][name]
                                      if contract["types"].get(name) else ""))
    else:
        plan.append("- 未在 case.json 中找到 output_contract，按题面通用字段交付")
    plan.append("")
    plan.append("## 从任务书提取的图面要求")
    for hint in hints or ["（任务书未给出显式关键词，按通用科研图规范处理）"]:
        plan.append("- %s" % hint)
    plan.append("")
    plan.append("## 材料可读性")
    plan.append("- 可读文本 %d 字符，来自 %d 个文件" % (materials["chars"], len(materials["files"])))
    for miss in materials["missing"]:
        plan.append("- ⚠ `%s`：%s" % (os.path.basename(miss["path"]), miss["reason"]))
    plan.append("")
    plan.append("## 下一步")
    plan.append("1. 依据真实材料写 `%s/diagram_spec.json`（实体/关系/来源定位）"
                % args.work)
    plan.append("2. `python3 render.py --spec ... --out /app/output --materials ...`")
    plan.append("3. `python3 finalize.py --case ... --output /app/output --work ...`")
    with open(os.path.join(args.work, "TASK_PLAN.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(plan) + "\n")

    result = {"status": "inspected", "work": os.path.abspath(args.work),
              "files": len(files), "case_id": case_id,
              "contract_fields": contract["fields"],
              "materials_chars": materials["chars"],
              "missing_materials": [os.path.basename(m["path"]) for m in materials["missing"]]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

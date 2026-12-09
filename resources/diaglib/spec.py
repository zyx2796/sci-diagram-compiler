"""Diagram spec: normalize, repair, derive.

The agent authors a compact JSON spec (entities, relations, data bindings). This
module turns it into a predictable structure so layout/emit never has to trust it.
Every repair is recorded: a silently "fixed" spec would hide a bad extraction.
"""

import json
import os
import re

EDGE_TYPES = {
    # type -> (legend label, glyph family)
    "activation": ("Activation", "arrow"),
    "inhibition": ("Inhibition", "tbar"),
    "binding": ("Binding / interaction", "bar"),
    "modification": ("Post-translational modification", "arrow_p"),
    "translocation": ("Translocation", "dashed_arrow"),
    "sequence": ("Sequence / next step", "arrow"),
    "association": ("Association (no direction)", "bar"),
    "containment": ("Contains", "containment"),
    "flow": ("Flow", "arrow"),
    "yes": ("Yes", "arrow"),
    "no": ("No", "arrow"),
}

NODE_SHAPES = ("rect", "rounded", "ellipse", "diamond", "hexagon", "note", "cylinder")
NODE_CATEGORIES = ("entity", "process", "decision", "start", "end", "data", "note", "compartment")

FIGURE_TYPES = ("relationship", "flow", "chart", "auto")

STYLE_DEFAULTS = {
    "preset": "journal_double",      # journal_double | journal_single | slide
    "palette": "okabe_ito",
    "font_size_pt": 7.0,
    "title_size_pt": 9.0,
    "line_width": 1.0,
    "corner_radius": 3.0,
    "node_pad_x": 7.0,
    "node_pad_y": 5.0,
    "rank_gap": 34.0,
    "node_gap": 18.0,
    "margin": 14.0,
    "arrow_head_len": 6.0,
    "arrow_head_w": 5.2,
    "show_legend": True,
    "legend_position": "bottom",
    "dpi": 400,
    "background": "white",
    "fit_width": True,
}

PRESETS = {
    "journal_single": {"width_mm": 85.0, "height_mm": None},
    "journal_double": {"width_mm": 170.0, "height_mm": None},
    "slide": {"width_mm": 254.0, "height_mm": None},
}

# Colourblind-safe qualitative palette (Okabe & Ito 2008) + neutrals for context.
PALETTES = {
    "okabe_ito": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00",
                  "#56B4E9", "#000000", "#8C8C8C"],
    "muted": ["#3B6EA5", "#B5651D", "#4C8C4A", "#8C5A8C", "#8C7A2E",
              "#5B8FA8", "#333333", "#9A9A9A"],
}

_UNITS = (r"%|％|h|hr|hrs|min|s|sec|ms|d|day|days|wk|week|months|"
          r"nM|μM|uM|mM|pM|M|mol|nmol|μmol|umol|mmol|"
          r"fg|pg|ng|μg|ug|mg|g|kg|"
          r"fL|pL|nL|μL|uL|mL|ml|L|"
          r"nm|μm|um|mm|cm|m|"
          r"°C|K|Da|kDa|bp|kb|Mb|Gb|Gy|mGy|cGy|J|kJ|W|kW|V|mV|mA|A|nA|Hz|kHz|MHz|GHz|ppm|"
          r"rpm|rcf|g-force|OD|copies|CFU|PFU|cells|个|例|次|只|株|fold|×|x")
# Units matter: "12.5%" or "500 ng/mL" with a unit that never appears in the source is
# the exact hallucination the rubric names. A bare number is not checked (panel letters,
# figure numbers), so the unit group is mandatory.
NUM_RE = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?)\s*(" + _UNITS + r")(?![\w])", re.I)


def load(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def load_soft(path, default=None):
    """A malformed spec must degrade delivery, not crash it."""
    try:
        if path and os.path.isfile(path):
            return json.load(open(path, "r", encoding="utf-8-sig"))
    except Exception:
        pass
    return {} if default is None else default


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _coerce_str(value, default=""):
    if value is None:
        return default
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return default


def normalize(raw, notes=None):
    """Return (spec, style, notes). Never raises on a wrong-typed field."""
    notes = notes if notes is not None else []
    raw = raw if isinstance(raw, dict) else {}

    spec = {}
    spec["schema_version"] = _coerce_str(raw.get("schema_version"), "1.0")
    spec["figure_type"] = _coerce_str(raw.get("figure_type"), "auto").lower()
    if spec["figure_type"] not in FIGURE_TYPES:
        notes.append("figure_type %r is not recognized; falling back to auto" % spec["figure_type"])
        spec["figure_type"] = "auto"

    spec["title"] = _coerce_str(raw.get("title"))
    spec["caption"] = _coerce_str(raw.get("caption"))

    # --- groups / compartments -------------------------------------------------
    groups = []
    seen_groups = set()
    for i, g in enumerate(_as_list(raw.get("groups"))):
        if isinstance(g, str):
            g = {"id": g, "label": g}
            notes.append("group %d was a bare string; treated as id and label" % (i + 1))
        if not isinstance(g, dict):
            notes.append("group %d is not an object; dropped" % (i + 1))
            continue
        gid = _coerce_str(g.get("id")) or "G%d" % (i + 1)
        if gid in seen_groups:
            notes.append("duplicate group id %r; later one ignored" % gid)
            continue
        seen_groups.add(gid)
        groups.append({
            "id": gid,
            "label": _coerce_str(g.get("label")) or gid,
            "kind": _coerce_str(g.get("kind"), "compartment"),
            "order": g.get("order") if isinstance(g.get("order"), int) else i,
            "style": _coerce_str(g.get("style"), "dashed"),
        })
    spec["groups"] = groups

    # --- nodes -----------------------------------------------------------------
    nodes, seen = [], set()
    for i, n in enumerate(_as_list(raw.get("nodes"))):
        if isinstance(n, str):
            n = {"id": n, "label": n}
            notes.append("node %d was a bare string; treated as id and label" % (i + 1))
        if not isinstance(n, dict):
            notes.append("node %d is not an object; dropped" % (i + 1))
            continue
        nid = _coerce_str(n.get("id")) or "N%d" % (i + 1)
        if nid in seen:
            notes.append("duplicate node id %r; later one ignored" % nid)
            continue
        seen.add(nid)
        shape = _coerce_str(n.get("shape"), "rounded").lower()
        if shape not in NODE_SHAPES:
            notes.append("node %r has unknown shape %r; using rounded" % (nid, shape))
            shape = "rounded"
        category = _coerce_str(n.get("kind"), "entity").lower()
        if category not in NODE_CATEGORIES:
            category = "entity"
        label = _coerce_str(n.get("label")) or nid
        nodes.append({
            "id": nid,
            "label": label,
            "detail": _coerce_str(n.get("detail")),
            "kind": category,
            "shape": shape,
            "group": _coerce_str(n.get("group")) or None,
            "fill_role": _coerce_str(n.get("fill_role"), "primary"),
            "emphasis": _coerce_str(n.get("emphasis"), "normal"),
            "source": _norm_source(n.get("source"), notes, "node %r" % nid),
            "max_width": n.get("max_width") if isinstance(n.get("max_width"), (int, float)) else None,
        })
    spec["nodes"] = nodes

    known_groups = {g["id"] for g in groups}
    for n in spec["nodes"]:
        if n["group"] and n["group"] not in known_groups:
            notes.append("node %r references unknown group %r; group binding dropped"
                         % (n["id"], n["group"]))
            n["group"] = None

    # --- edges -----------------------------------------------------------------
    edges, seen_edges = [], set()
    for i, e in enumerate(_as_list(raw.get("edges")) or _as_list(raw.get("relations"))):
        if not isinstance(e, dict):
            notes.append("edge %d is not an object; dropped" % (i + 1))
            continue
        src = _coerce_str(e.get("from") or e.get("source") or e.get("src"))
        dst = _coerce_str(e.get("to") or e.get("target") or e.get("dst"))
        if not src or not dst:
            notes.append("edge %d is missing an endpoint; dropped" % (i + 1))
            continue
        etype = _coerce_str(e.get("type"), "activation").lower()
        if etype not in EDGE_TYPES:
            notes.append("edge %s->%s has unknown type %r; using association" % (src, dst, etype))
            etype = "association"
        key = (src, dst, etype, _coerce_str(e.get("label")))
        if key in seen_edges:
            notes.append("duplicate edge %s->%s; later one ignored" % (src, dst))
            continue
        seen_edges.add(key)
        edges.append({
            "from": src,
            "to": dst,
            "type": etype,
            "label": _coerce_str(e.get("label")),
            "source": _norm_source(e.get("source"), notes, "edge %s->%s" % (src, dst)),
            "route": _coerce_str(e.get("route"), "auto"),
            "strength": _coerce_str(e.get("strength"), "primary"),
        })
    spec["edges"] = edges

    node_ids = {n["id"] for n in spec["nodes"]}
    dropped = [e for e in spec["edges"] if e["from"] not in node_ids or e["to"] not in node_ids]
    if dropped:
        notes.append("%d edge(s) referenced undeclared nodes and were dropped: %s"
                     % (len(dropped), "; ".join("%s->%s" % (e["from"], e["to"]) for e in dropped[:4])))
    spec["edges"] = [e for e in spec["edges"] if e["from"] in node_ids and e["to"] in node_ids]

    loops = [e for e in spec["edges"] if e["from"] == e["to"]]
    if loops:
        notes.append("%d self-loop(s) dropped" % len(loops))
        spec["edges"] = [e for e in spec["edges"] if e["from"] != e["to"]]

    # --- chart binding ---------------------------------------------------------
    chart = raw.get("chart") if isinstance(raw.get("chart"), dict) else {}
    spec["chart"] = {
        "type": _coerce_str(chart.get("type"), "bar").lower(),
        "data": _coerce_str(chart.get("data")),
        "x": _coerce_str(chart.get("x")),
        "y": _coerce_str(chart.get("y")),
        "group": _coerce_str(chart.get("group")),
        "error": _coerce_str(chart.get("error")),
        "xlabel": _coerce_str(chart.get("xlabel")),
        "ylabel": _coerce_str(chart.get("ylabel")),
        "units": _coerce_str(chart.get("units")),
        "sort": _coerce_str(chart.get("sort"), "asis"),
        "log_y": bool(chart.get("log_y")),
        "reference_lines": _as_list(chart.get("reference_lines")),
    }
    if spec["figure_type"] == "auto":
        spec["figure_type"] = "chart" if spec["chart"].get("data") else (
            "flow" if any(n["kind"] in ("start", "end", "decision") for n in spec["nodes"])
            else "relationship")
        notes.append("figure_type resolved to %r from spec content" % spec["figure_type"])

    # --- annotations -----------------------------------------------------------
    ann = []
    for i, a in enumerate(_as_list(raw.get("annotations"))):
        if isinstance(a, str):
            a = {"text": a}
        if not isinstance(a, dict):
            continue
        ann.append({
            "text": _coerce_str(a.get("text")),
            "anchor": _coerce_str(a.get("anchor")) or None,
            "kind": _coerce_str(a.get("kind"), "note"),
            "source": _norm_source(a.get("source"), notes, "annotation %d" % (i + 1)),
        })
    spec["annotations"] = [a for a in ann if a["text"]]

    # --- legend ----------------------------------------------------------------
    legend = []
    for item in _as_list(raw.get("legend")):
        if isinstance(item, str):
            legend.append({"kind": item, "label": EDGE_TYPES.get(item, (item, ""))[0]})
            continue
        if not isinstance(item, dict):
            continue
        legend.append({
            "kind": _coerce_str(item.get("kind")) or "custom",
            "label": _coerce_str(item.get("label")) or _coerce_str(item.get("kind")),
            "color": _coerce_str(item.get("color")) or None,
        })
    spec["legend"] = legend

    # --- style -----------------------------------------------------------------
    raw_style = raw.get("style") if isinstance(raw.get("style"), dict) else {}
    style = dict(STYLE_DEFAULTS)
    for k, v in raw_style.items():
        if k in ("preset", "palette", "legend_position", "background"):
            style[k] = _coerce_str(v, style[k])
        elif isinstance(v, (int, float, bool)):
            style[k] = v
        elif v is not None:
            notes.append("style.%s has unsupported value; default kept" % k)
    if style["palette"] not in PALETTES:
        notes.append("unknown palette %r; using okabe_ito" % style["palette"])
        style["palette"] = "okabe_ito"
    if style["preset"] not in PRESETS:
        notes.append("unknown preset %r; using journal_double" % style["preset"])
        style["preset"] = "journal_double"

    width_mm = raw.get("width_mm")
    if isinstance(width_mm, (int, float)) and 40 <= width_mm <= 400:
        style["width_mm"] = float(width_mm)
        style["width_explicit"] = True
    else:
        if width_mm is not None:
            notes.append("width_mm %r out of range; preset width used" % (width_mm,))
        style["width_mm"] = PRESETS[style["preset"]]["width_mm"]
        # An unnamed preset is indistinguishable from the default, so only a
        # declared width or a deliberately chosen preset counts as "the author
        # decided the column width". Otherwise the canvas may shrink to content.
        style["width_explicit"] = bool(raw_style.get("preset"))
    height_mm = raw.get("height_mm")
    style["height_mm"] = float(height_mm) if isinstance(height_mm, (int, float)) and height_mm > 0 else None
    style["palette_colors"] = PALETTES[style["palette"]]

    # --- panels (optional multi-panel figure) ----------------------------------
    panels = []
    for i, p in enumerate(_as_list(raw.get("panels"))):
        if not isinstance(p, dict):
            continue
        panels.append({
            "id": _coerce_str(p.get("id")) or chr(65 + i),
            "title": _coerce_str(p.get("title")),
            "nodes": _coerce_str(p.get("nodes")),
        })
    spec["panels"] = panels

    # --- declared edits (source-preserving modification record) --------------
    edits = []
    for i, ed in enumerate(_as_list(raw.get("edits"))):
        if not isinstance(ed, dict):
            notes.append("edit %d is not an object; dropped" % (i + 1))
            continue
        edits.append({
            "element": _coerce_str(ed.get("element")) or _coerce_str(ed.get("target")),
            "action": _coerce_str(ed.get("action"), "changed"),
            "from": _coerce_str(ed.get("from") or ed.get("before")),
            "to": _coerce_str(ed.get("to") or ed.get("after")),
            "reason": _coerce_str(ed.get("reason")),
        })
    spec["edits"] = edits

    spec["notes_raw"] = _coerce_str(raw.get("notes"))
    spec["uncertainty_raw"] = _as_list(raw.get("uncertainty"))
    return spec, style, notes


def _norm_source(value, notes, where):
    if value is None:
        return None
    if isinstance(value, str):
        return {"file": value, "locator": "", "quote": ""}
    if not isinstance(value, dict):
        notes.append("%s has a non-object source; dropped" % where)
        return None
    return {
        "file": _coerce_str(value.get("file")),
        "locator": _coerce_str(value.get("locator")),
        "quote": _coerce_str(value.get("quote")),
        "page": value.get("page"),
        "table": _coerce_str(value.get("table")),
        "cell": _coerce_str(value.get("cell")),
    }


def derive_legend(spec):
    """Legend is derived from what the figure actually draws, never hand-asserted.

    A hand-written legend that disagrees with the drawn glyphs is the single most
    common reviewer complaint, so the drawn types win and the spec legend only
    supplies ordering/extra prose.
    """
    used = []
    for e in spec["edges"]:
        t = e["type"]
        if t not in [u["kind"].replace("edge:", "") for u in used]:
            used.append({"kind": "edge:" + t, "label": EDGE_TYPES.get(t, (t, ""))[0]})
    for n in spec["nodes"]:
        if n["kind"] in ("process", "decision", "data", "start", "end"):
            k = "node:" + n["kind"]
            if k not in [u["kind"] for u in used] and spec["figure_type"] != "relationship":
                used.append({"kind": k, "label": n["kind"].capitalize()})

    declared = {i["kind"]: i for i in spec["legend"]}
    out = []
    for item in used:
        if item["kind"] in declared and declared[item["kind"]]["label"]:
            item = dict(item, label=declared[item["kind"]]["label"])
        out.append(item)
    # keep declared custom entries (e.g. colour keys for entities) not tied to glyphs
    for item in spec["legend"]:
        if item["kind"].startswith("color:") and item["kind"] not in [o["kind"] for o in out]:
            out.append(item)
    return out


def numeric_tokens(text):
    """Numeric tokens with their unit, normalized for grounding checks."""
    out = []
    for m in NUM_RE.finditer(text or ""):
        raw = m.group(0).strip()
        num = m.group(1).replace(",", "")
        unit = (m.group(2) or "").strip()
        out.append({"raw": raw, "number": num, "unit": unit})
    return out


def figure_text_units(spec):
    """Every human-visible string that must be traceable, with its element id."""
    items = []
    for n in spec["nodes"]:
        items.append({"id": "node:" + n["id"], "text": n["label"], "kind": "entity",
                      "source": n["source"]})
        if n.get("detail"):
            items.append({"id": "node:%s:detail" % n["id"], "text": n["detail"],
                          "kind": "attribute", "source": n["source"]})
    for e in spec["edges"]:
        if e["label"]:
            items.append({"id": "edge:%s->%s" % (e["from"], e["to"]), "text": e["label"],
                          "kind": "relation", "source": e["source"]})
    for a in spec["annotations"]:
        items.append({"id": "annotation:%s" % a["text"][:24], "text": a["text"],
                      "kind": "annotation", "source": a["source"]})
    if spec["chart"].get("ylabel"):
        items.append({"id": "chart:ylabel", "text": spec["chart"]["ylabel"], "kind": "axis",
                      "source": None})
    return items


def stats(spec):
    types = {}
    for e in spec["edges"]:
        types[e["type"]] = types.get(e["type"], 0) + 1
    return {
        "nodes": len(spec["nodes"]),
        "edges": len(spec["edges"]),
        "groups": len(spec["groups"]),
        "annotations": len(spec["annotations"]),
        "edge_types": types,
        "sourced_nodes": sum(1 for n in spec["nodes"] if n["source"]),
        "sourced_edges": sum(1 for e in spec["edges"] if e["source"]),
        "figure_type": spec["figure_type"],
    }

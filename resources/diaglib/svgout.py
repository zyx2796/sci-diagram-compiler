"""Dependency-free SVG emitter.

Used when matplotlib is unavailable. Same layout object, same geometry, plain
string building. Text is emitted as <text>/<tspan> so the file stays editable in
Illustrator, Inkscape, Figma and PowerPoint; nothing is converted to outlines.
"""

import math
from xml.sax.saxutils import escape

from . import geom


def _mm(pt):
    return pt / 72.0 * 25.4


def _num(v):
    return ("%.2f" % v).rstrip("0").rstrip(".")


def _tint_hex(hex_color, amount):
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    r = int(r + (255 - r) * amount)
    g = int(g + (255 - g) * amount)
    b = int(b + (255 - b) * amount)
    return "#%02X%02X%02X" % (r, g, b)


def _dim_hex(hex_color, amount):
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02X%02X%02X" % (int(r * (1 - amount)), int(g * (1 - amount)), int(b * (1 - amount)))


def emit(layout, spec, style, outdir, stem="figure", font=None, formats=("svg",)):
    import os
    os.makedirs(outdir, exist_ok=True)
    w, h = layout["canvas"]["w"], layout["canvas"]["h"]
    family = (font or {}).get("family") or "DejaVu Sans"
    palette = style["palette_colors"]
    lw = style["line_width"]
    out = []
    add = out.append

    add('<?xml version="1.0" encoding="UTF-8"?>')
    add('<svg xmlns="http://www.w3.org/2000/svg" '
        'width="%smm" height="%smm" viewBox="0 0 %s %s" '
        'data-generator="diaglib %s">' % (_num(_mm(w)), _num(_mm(h)), _num(w), _num(h), "1.0"))
    add('<title>%s</title>' % escape(layout.get("title") or "scientific diagram"))
    add('<desc>Layered vector diagram; every element carries an id and data-entity so it '
        'can be edited or traced back to source.</desc>')

    # layers keep the document navigable in Illustrator / Inkscape
    add('<g id="layer-background">')
    add('<rect x="0" y="0" width="%s" height="%s" fill="%s"/>'
        % (_num(w), _num(h), style["background"]))
    add('</g>')

    add('<g id="layer-compartments">')
    for g in layout["groups"]:
        add('<g id="group-%s" data-group="%s">' % (escape(g["id"]), escape(g["id"])))
        add('<rect x="%s" y="%s" width="%s" height="%s" rx="6" fill="none" '
            'stroke="%s" stroke-width="%s" stroke-dasharray="5 3"/>'
            % (_num(g["x"]), _num(g["y"]), _num(g["w"]), _num(g["h"]),
               _dim_hex(palette[7], 0.25), _num(lw * 0.9)))
        add('<text x="%s" y="%s" font-family="%s" font-size="%s" fill="%s" '
            'font-style="italic">%s</text>'
            % (_num(g["x"] + 5), _num(g["y"] + 10), escape(family),
               _num(style["font_size_pt"] * 0.92), _dim_hex(palette[7], 0.35),
               escape(g["label"])))
        add('</g>')
    add('</g>')

    add('<g id="layer-edges">')
    for e in layout["edges"]:
        color = (palette[0] if e["type"] in ("activation", "sequence", "flow", "yes", "no")
                 else palette[1] if e["type"] in ("inhibition", "modification")
                 else _dim_hex(palette[7], 0.35))
        pts = e.get("points") or [e["p0"], e["tip"]]
        p0, tip = pts[0], pts[-1]
        dx, dy = tip[0] - pts[-2][0], tip[1] - pts[-2][1]
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        head_len, head_w = style["arrow_head_len"], style["arrow_head_w"]
        end = tip
        if e["type"] != "inhibition":
            end = (tip[0] - ux * head_len, tip[1] - uy * head_len)
        poly = [pt for pt in pts[:-1]] + [end]
        poly_attr = " ".join("%s,%s" % (_num(x), _num(y)) for x, y in poly)
        add('<g id="edge-%s-%s" data-from="%s" data-to="%s" data-relation="%s">'
            % (escape(e["from"]), escape(e["to"]), escape(e["from"]), escape(e["to"]),
               escape(e["type"])))
        add('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" '
            'stroke-linejoin="miter"%s/>'
            % (poly_attr, color, _num(lw),
               ' stroke-dasharray="4 2.5"' if e["dashed"] else ""))
        if e["type"] in ("activation", "sequence", "flow", "yes", "no", "translocation",
                         "modification"):
            bx, by = tip[0] - ux * head_len, tip[1] - uy * head_len
            px, py = -uy * head_w / 2.0, ux * head_w / 2.0
            add('<polygon points="%s,%s %s,%s %s,%s" fill="%s"/>'
                % (_num(tip[0]), _num(tip[1]), _num(bx + px), _num(by + py),
                   _num(bx - px), _num(by - py), color))
        elif e["type"] == "inhibition":
            bx0, by0 = tip[0] - ux * 2.0, tip[1] - uy * 2.0
            px, py = -uy * head_w * 1.3, ux * head_w * 1.3
            add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"/>'
                % (_num(bx0 - px), _num(by0 - py), _num(bx0 + px),
                   _num(by0 + py), color, _num(lw * 1.9)))
        elif e["type"] == "binding":
            add('<circle cx="%s" cy="%s" r="1.5" fill="%s"/>'
                % (_num(tip[0]), _num(tip[1]), color))
        if e["label"]:
            mx, my = e.get("label_pos") or ((p0[0] + tip[0]) / 2.0, (p0[1] + tip[1]) / 2.0)
            add('<text x="%s" y="%s" font-family="%s" font-size="%s" fill="%s" '
                'text-anchor="middle" dominant-baseline="middle">%s</text>'
                % (_num(mx), _num(my), escape(family), _num(style["font_size_pt"] * 0.8),
                   _dim_hex(palette[7], 0.15), escape(e["label"])))
        add('</g>')
    add('</g>')

    add('<g id="layer-nodes">')
    for nid, n in layout["nodes"].items():
        x0, y0 = n["cx"] - n["w"] / 2.0, n["cy"] - n["h"] / 2.0
        base = palette[0]
        fill = _tint_hex(base, 0.86)
        add('<g id="node-%s" data-entity="%s" data-kind="%s">'
            % (escape(nid), escape(n["label"]), escape(n["kind"])))
        if n["shape"] == "ellipse":
            add('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s" stroke="%s" '
                'stroke-width="%s"/>' % (_num(n["cx"]), _num(n["cy"]), _num(n["w"] / 2),
                                         _num(n["h"] / 2), fill, base, _num(lw)))
        else:
            radius = 0 if n["shape"] == "rect" else style["corner_radius"]
            add('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" '
                'stroke="%s" stroke-width="%s"/>'
                % (_num(x0), _num(y0), _num(n["w"]), _num(n["h"]), _num(radius), fill,
                   base, _num(lw)))
        block_h = len(n["lines"]) * n["line_h"] + (
            len(n["detail_lines"]) * n["detail_h"] + 1.5 if n["detail_lines"] else 0)
        top = n["cy"] - block_h / 2.0
        add('<text x="%s" y="%s" font-family="%s" font-size="%s" fill="#111111" '
            'text-anchor="middle" font-weight="%s">'
            % (_num(n["cx"]), _num(top + n["line_h"] * 0.76), escape(family),
               _num(n["font"]), "bold" if n.get("emphasis") == "strong" else "normal"))
        for i, line in enumerate(n["lines"]):
            dy = 0 if i == 0 else n["line_h"]
            add('<tspan x="%s" dy="%s">%s</tspan>'
                % (_num(n["cx"]), _num(dy), escape(line)))
        add('</text>')
        if n["detail_lines"]:
            dtop = top + len(n["lines"]) * n["line_h"] + 0.8
            add('<text x="%s" y="%s" font-family="%s" font-size="%s" fill="#444444" '
                'text-anchor="middle">' % (_num(n["cx"]), _num(dtop + n["detail_h"] * 0.76),
                                           escape(family), _num(n["detail_font"])))
            for i, line in enumerate(n["detail_lines"]):
                add('<tspan x="%s" dy="%s">%s</tspan>'
                    % (_num(n["cx"]), _num(0 if i == 0 else n["detail_h"]), escape(line)))
            add('</text>')
        add('</g>')
    add('</g>')

    add('<g id="layer-legend">')
    for it in layout["legend"]["items"]:
        y = layout["legend"]["y"] + it["y"]
        x = it["x"]
        kind = it["kind"]
        if kind.startswith("edge:"):
            etype = kind.split(":", 1)[1]
            color = palette[0] if etype in ("activation", "sequence", "flow", "yes", "no") else (
                palette[1] if etype == "inhibition" else _dim_hex(palette[7], 0.35))
            add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"%s/>'
                % (_num(x), _num(y), _num(x + 15), _num(y), color, _num(lw),
                   ' stroke-dasharray="4 2.5"' if etype in ("translocation", "association") else ""))
            if etype in ("activation", "sequence", "flow", "yes", "no"):
                add('<polygon points="%s,%s %s,%s %s,%s" fill="%s"/>'
                    % (_num(x + 15), _num(y), _num(x + 9), _num(y - 2.4),
                       _num(x + 9), _num(y + 2.4), color))
            elif etype == "inhibition":
                add('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s"/>'
                    % (_num(x + 14), _num(y - 3.2), _num(x + 14), _num(y + 3.2),
                       color, _num(lw * 1.6)))
        elif kind.startswith("node:"):
            add('<rect x="%s" y="%s" width="12" height="6.8" rx="1.6" fill="%s" '
                'stroke="%s" stroke-width="%s"/>'
                % (_num(x + 1), _num(y - 3.4), _tint_hex(palette[0], 0.86), palette[0],
                   _num(lw * 0.8)))
        add('<text x="%s" y="%s" font-family="%s" font-size="%s" fill="#222222">%s</text>'
            % (_num(x + 20), _num(y + 2.6), escape(family), _num(style["font_size_pt"] * 0.92),
               escape(it["label"])))
    add('</g>')

    note = layout.get("note") or {}
    if note.get("lines"):
        add('<g id="layer-annotations">')
        for i, line in enumerate(note["lines"]):
            add('<text x="%s" y="%s" font-family="%s" font-size="%s" fill="#333333">%s</text>'
                % (_num(note["x"]), _num(note["y"] + (i + 0.82) * note["size_pt"] * 1.4),
                   escape(family), _num(note["size_pt"]), escape(line)))
        add('</g>')

    if layout.get("title"):
        tx, ty = layout["title_pos"]
        add('<g id="layer-title"><text x="%s" y="%s" font-family="%s" font-size="%s" '
            'fill="#111111" text-anchor="middle" font-weight="bold">%s</text></g>'
            % (_num(tx), _num(ty), escape(family), _num(style["title_size_pt"]),
               escape(layout["title"])))

    add('</svg>')
    path = os.path.join(outdir, stem + ".svg")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    return {"formats": {"svg": path}, "renderer": "diaglib-svg",
            "font": {"family": family, "path": (font or {}).get("path"),
                     "verified": (font or {}).get("verified"),
                     "status": (font or {}).get("status", "ok")},
            "measured": {}, "canvas_pt": [round(w, 2), round(h, 2)]}

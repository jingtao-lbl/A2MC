#!/usr/bin/env python
"""Draw the FULL mechanism network of a set of parameters: the knowledge graph's edges plus its gaps.

visibility: public
Author: Jing Tao with Claude on Perlmutter

`write-report` requires each cycle report to show the mechanism network of every parameter the cycle
tested, as a figure. This draws it from the profile's knowledge graph (the same graph
`tools/kb_network.py` queries) and overlays the GAP CANDIDATES the cycle staged
(`graph_gap_candidates.yaml`, `tools/graph_gaps.py`), so the reader sees the whole mechanism and
which part of it the graph does not yet hold.

WHAT IS DRAWN.
  * every directed `parameter -> controls -> mechanism -> affects -> output` path, at most --hops
    edges, from each named parameter to each named output (the outputs the caller names: the scored
    variables, and any other output the reasoning is about);
  * the mechanisms each named parameter controls, even where they reach no named output;
  * `depends_on` couplings among the named parameters (dotted, undirected); a coupling a gap candidate
    stages is drawn as a gap, below, not as a coupling the graph holds;
  * every stored controls/affects edge between two nodes already drawn;
  * every gap candidate touching a drawn node, iterated so a chain through a NEW node is drawn
    whole: dashed vermillion, labelled with its id, its source line listed beneath the figure. A
    candidate reviewed `rejected` is not drawn: its edge was found false, and the legend calls a drawn
    gap "confirmed in model source".
Columns: parameters, mechanisms, other outputs, the named outputs. A node the graph does not have is
outlined dashed. Blue marks a parameter's direct effect on an output (no mechanism named), grey every
other stored edge; an edge spanning more than one column is drawn curved, whatever its kind, bent so it
passes no node box but its own two ends where any tried bend allows (the .json records each such edge's bend
and any box it still crosses), and a gap's id sits on its own curve, at the curve's midpoint. `--annotate` adds a small line under a node (e.g. what a run measured there),
from a CSV with columns `node,label`.

Writes <out>.png and <out>.json (the drawn nodes and edges, and what each edge rests on).

Usage:
    python tools/plot_kb_network.py --model ecosim --params RTFQ VRNXI DMLF \\
        --outputs ECO_GPP_col ECO_RH_col ECO_RA_col ECO_ET_col --hops 3 \\
        --gaps <report dir>/graph_gap_candidates.yaml [--annotate measured.csv] \\
        --title "<the finding>" --out <report dir>/fig_mechanism_graph
Exit 0 drawn; 1 a gap file fails `tools/graph_gaps.py check`; 2 bad usage, no profile, no node found.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import sys
import textwrap
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FLOW = ("controls", "affects")
COL = {"parameter": 0, "mechanism": 1, "output": 2, "named": 3, "category": 1}
FILL = {"parameter": "#D6E9F8", "mechanism": "#D4EFE5", "output": "#EEEEEE", "category": "#F3E8D3"}
EDGE = {"parameter": "#0072B2", "mechanism": "#009E73", "output": "#777777", "category": "#B07D2B"}
GAP = "#D55E00"
DIRECT = "#56B4E9"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def build(g, params, outputs, mechanisms, hops, gap_docs):
    """-> (nodes {id: info}, edges [(a, rel, b, kind, meta)], gaps used [candidate dicts])."""
    nodes: dict[str, dict] = {}
    edges: dict[tuple[str, str, str], tuple[str, dict]] = {}

    def add(nid, named=False, new=None):
        typ = nid.split(":", 1)[0]
        info = nodes.setdefault(nid, dict(type=typ, named=False, in_graph=nid in g.nodes, desc=""))
        info["named"] |= named
        if new:
            info["desc"] = new
        return nid

    for p in params:
        add(p, named=True)
        for t, at in g.out.get(p, []):
            if at["relation_type"] == "controls" and t.startswith("mechanism:"):
                add(t)
                edges[(p, "controls", t)] = ("stored", {})
    for m in mechanisms:
        add(m, named=True)
    for o in outputs:
        add(o, named=True)
    for p in params:
        for o in outputs:
            for path in g.paths(p, o, hops):
                for a, b in zip(path, path[1:]):
                    add(a), add(b)
                    rel = next(at["relation_type"] for t, at in g.out[a] if t == b and at["relation_type"] in FLOW)
                    edges[(a, rel, b)] = ("stored", {})
    for i, p in enumerate(params):
        for q in params[i + 1:]:
            if any(t == q and at["relation_type"] == "depends_on" for t, at in g.out.get(p, [])) or \
                    any(t == p and at["relation_type"] == "depends_on" for t, at in g.out.get(q, [])):
                edges[(p, "depends_on", q)] = ("stored", {})
    used, changed = [], True
    cands = [(c, d.get("new_nodes") or {}) for d in gap_docs for c in d["candidates"]
             if c.get("review") != "rejected"]   # a rejected edge was found false; never draw it as confirmed
    while changed:
        changed = False
        for c, new_nodes in cands:
            if c in used or not (c["from"] in nodes or c["to"] in nodes):
                continue
            for end in ("from", "to"):
                add(c[end], new=new_nodes.get(c[end]))
            edges[(c["from"], c["relation"], c["to"])] = ("gap", c)
            used.append(c)
            changed = True
    drawn = set(nodes)
    for a in drawn:
        for b, at in g.out.get(a, []):
            if b in drawn and at["relation_type"] in FLOW and (a, at["relation_type"], b) not in edges:
                edges[(a, at["relation_type"], b)] = ("stored", {})
    return nodes, [(a, r, b, k, m) for (a, r, b), (k, m) in edges.items()], used


def layout(nodes, edges, params):
    """Columns by type, ordered within a column by the mean row of each node's neighbours."""
    has_inner = any(i["type"] == "output" and not i["named"] for i in nodes.values())
    col = {}
    for n, i in nodes.items():
        c = COL["named" if (i["type"] == "output" and i["named"]) else i["type"]]
        col[n] = c if (c != 3 or has_inner) else 2
    cols = defaultdict(list)
    for n in nodes:
        cols[col[n]].append(n)
    cols[0] = [p for p in params if p in nodes] + [n for n in cols[0] if n not in params]
    nbr = defaultdict(set)
    for a, _, b, _, _ in edges:
        nbr[a].add(b), nbr[b].add(a)
    row = {n: i for c in cols for i, n in enumerate(cols[c])}
    for _ in range(3):
        for c in sorted(cols)[1:]:
            cols[c].sort(key=lambda n: (sum(row[m] for m in nbr[n] if col[m] < c) /
                                        max(1, sum(1 for m in nbr[n] if col[m] < c))) if any(col[m] < c for m in nbr[n]) else 1e9)
            for i, n in enumerate(cols[c]):
                row[n] = i
    height = max(len(v) for v in cols.values())
    pos = {}
    for c, members in cols.items():
        off = (height - len(members)) / 2.0
        for i, n in enumerate(members):
            pos[n] = (c, -(off + i))
    return pos, height, max(cols) + 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--profile")
    ap.add_argument("--params", nargs="+", required=True)
    ap.add_argument("--outputs", nargs="+", required=True,
                    help="the outputs to draw: the scored variables, and any other the reasoning is about")
    ap.add_argument("--mechanisms", nargs="*", default=[])
    ap.add_argument("--hops", type=int, default=3)
    ap.add_argument("--gaps", nargs="*", type=Path, default=[], help="graph_gap_candidates.yaml file(s)")
    ap.add_argument("--annotate", type=Path, help="CSV node,label: a small line drawn under that node")
    ap.add_argument("--title", default="")
    ap.add_argument("--out", required=True, type=Path, help="output path without extension")
    a = ap.parse_args(argv)

    kp = _load("_kb_profile", "tools/kb_profile.py")
    try:
        profile = a.profile or kp.resolve_or_default(a.model).profile
    except kp.NoMatch as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    gp = REPO / "rag" / "graphs" / f"{profile}.json"
    if not gp.is_file():
        print(f"ERROR: rag/graphs/{profile}.json absent", file=sys.stderr)
        return 2
    kn = _load("_kb_network", "tools/kb_network.py")
    g = kn.Graph(gp)
    gg = _load("_graph_gaps", "tools/graph_gaps.py")
    gap_docs = []
    for f in a.gaps:
        errs, doc = gg.check(f, g)
        if errs:
            print(f"ERROR: {f} fails tools/graph_gaps.py check:\n  " + "\n  ".join(errs), file=sys.stderr)
            return 1
        if doc["profile"] != profile:
            print(f"ERROR: {f} is for profile {doc['profile']}, the graph drawn is {profile}", file=sys.stderr)
            return 1
        gap_docs.append(doc)

    def ids(kind, names):
        out = []
        for n in names:
            found = g.find(kind, n) or [f"{kind}:{n}"]
            out += found
        return out
    params, outputs, mechs = ids("parameter", a.params), ids("output", a.outputs), ids("mechanism", a.mechanisms)
    absent = [n for n in params + outputs + mechs if n not in g.nodes]
    nodes, edges, used = build(g, params, outputs, mechs, a.hops, gap_docs)
    still = [n for n in absent if not nodes.get(n, {}).get("desc")]
    if len(still) == len(params + outputs + mechs):
        print("ERROR: no named entity is a node of the graph or of a gap file", file=sys.stderr)
        return 2
    notes = {}
    if a.annotate:
        with open(a.annotate) as fh:
            for r in csv.DictReader(fh):
                notes.setdefault(r["node"] if ":" in r["node"] else next(
                    (n for n in nodes if n.split(":", 1)[1] == r["node"]), r["node"]), []).append(r["label"])

    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    plt.rcParams.update({"savefig.dpi": 200, "font.size": 8.5, "axes.titlesize": 10, "legend.fontsize": 8,
                         "legend.frameon": False})
    pos, height, ncol = layout(nodes, edges, params)
    gap_lines = [f"{c['id']}: {c['from'].split(':', 1)[1]} --{c['relation']}--> {c['to'].split(':', 1)[1]}  "
                 f"[{', '.join(c['source']) if isinstance(c['source'], list) else c['source']}]  {c['claim']}" for c in used]
    foot = sum(len(textwrap.wrap(s, 170)) for s in gap_lines)
    foot_in = (0.105 * foot + 0.15) if foot else 0.0     # 7.4 pt monospace, measured on a rendered footer
    fig_h = max(3.5, 0.62 * height + 1.6 + foot_in)
    fig, ax = plt.subplots(figsize=(3.6 * ncol + 1.0, fig_h))
    ax.set_xlim(-0.55, ncol - 0.45)
    ax.set_ylim(-height - 0.3, 0.9)
    ax.axis("off")
    heads = ["parameters", "mechanisms", "other outputs" if ncol == 4 else "outputs", "named outputs"]
    for c in range(ncol):
        ax.text(c, 0.7, heads[c] if ncol == 4 else (heads[c] if c < 2 else "outputs"), ha="center",
                fontsize=9, fontweight="bold", color="0.3")
    def label_of(n, i):
        name = n.split(":", 1)[1]
        if i["type"] == "mechanism":
            return "\n".join(textwrap.wrap(name.replace("_", " "), 22))
        return "\n".join(textwrap.wrap(name, 30))   # a variable name breaks only where it must
    # half-width of each node's box in data units, so an arrow starts and ends at the box edge
    unit_in = (3.6 * ncol + 1.0) / ncol
    hw = {n: 0.5 * max(len(l) for l in label_of(n, i).split("\n")) * 0.075 / unit_in + 0.05 for n, i in nodes.items()}
    gap_labels, style, specs = [], {}, []
    for a_, rel, b, kind, meta in edges:
        (x0, y0), (x1, y1) = pos[a_], pos[b]
        if rel == "depends_on":
            gap = kind == "gap"
            start, end = (x0 - hw[a_], y0), (x1 - hw[b], y1)
            ax.annotate("", xy=end, xytext=start,
                        arrowprops=dict(arrowstyle="-", ls="--" if gap else ":", color=GAP if gap else "0.5",
                                        lw=1.4 if gap else 1.0, connectionstyle="arc3,rad=-0.5", shrinkA=2, shrinkB=2))
            if gap:   # a coupling the graph lacks is a gap like any other: vermillion, dashed, labelled with its id
                style[(a_, rel, b)] = "gap"
                gap_labels.append((start, end, -0.5, meta["id"]))
            continue
        gap = kind == "gap"
        direct = nodes[a_]["type"] == "parameter" and nodes[b]["type"] == "output"   # no mechanism named
        span = abs(x1 - x0)                                                          # columns crossed
        rad = ((0.32 if span < 2.5 else 0.2) * (1 if y1 >= y0 else -1)) if span > 1 else 0.06   # around the boxes between
        color = GAP if gap else (DIRECT if direct else "0.45")
        style[(a_, rel, b)] = "gap" if gap else ("direct" if direct else "graph")
        # drawn once the layout is final: a curve spanning columns is routed around the boxes between (below)
        specs.append(dict(a=a_, rel=rel, b=b, gap=gap, meta=meta, color=color, span=span, rad=rad, rad0=rad,
                          p0=(x0 + hw[a_], y0), p2=(x1 - hw[b], y1)))
    node_text, node_artist = [], {}
    for n, i in nodes.items():
        x, y = pos[n]
        node_text.append(ax.text(x, y, label_of(n, i), ha="center", va="center", fontsize=8.5 if i["named"] else 8,
                fontweight="bold" if i["named"] else "normal",
                bbox=dict(boxstyle="round,pad=0.35", fc=FILL.get(i["type"], "white"),
                          ec=GAP if not i["in_graph"] else EDGE.get(i["type"], "0.4"),
                          ls="--" if not i["in_graph"] else "-", lw=1.4 if (i["named"] or not i["in_graph"]) else 0.8)))
        node_artist[n] = node_text[-1]
        for k, note in enumerate(notes.get(n, [])):
            ax.text(x, y - 0.3 - 0.17 * k, note, ha="center", va="top", fontsize=7.2, color="0.2",
                    bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.85))   # edges cross it
    handles = [Line2D([], [], color="0.45", lw=0.9, label=f"edge in the knowledge graph ({profile})"),
               Line2D([], [], color=DIRECT, lw=0.9, label="parameter affects output directly (graph; no mechanism named)"),
               Line2D([], [], color=GAP, lw=1.4, ls="--", label="gap: confirmed in model source, absent from the graph"),
               Line2D([], [], color="0.5", lw=1.0, ls=":", label="depends_on coupling (graph)")]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2, fontsize=8)
    foot_text, foot_short_in = None, 0.0
    if gap_lines:
        foot_text = fig.text(0.01, 0.005, "\n".join(l for s in gap_lines for l in textwrap.wrap(s, 170)),
                             fontsize=7.4, color="0.2", va="bottom", family="monospace")
        # MEASURE THE FOOTER, do not trust the per-line estimate above: it runs short by about 0.016 inch a
        # line, so a long footer grows up into the axes. The text's height in inches does not
        # change when the figure is resized, so grow the figure by the shortfall and reserve what was measured.
        h_in = foot_text.get_window_extent(renderer=fig.canvas.get_renderer()).height / fig.dpi + 0.15
        foot_short_in = h_in - foot_in
        if h_in > foot_in:
            fig_h += h_in - foot_in
            fig.set_size_inches(fig.get_size_inches()[0], fig_h)
            foot_in = h_in
    if a.title:
        fig.suptitle(a.title, fontsize=10)
    fig.tight_layout(rect=(0, foot_in / fig_h, 1, 0.97 if a.title else 1))
    # A gap's id goes on its own curve. arc3 bends in DISPLAY space (control point = chord midpoint +
    # rad * (dy, -dx)), so the curve's midpoint is the chord midpoint + rad/2 * (dy, -dx) there, which
    # is only knowable once the layout is final; placing it at the chord midpoint in data space put
    # long curved edges' ids on another edge's curve.
    # KEEP EVERY CURVE INSIDE THE AXES. arc3 bends in display space, so a long edge bows far past the
    # nodes it joins; with the axes sized to the nodes alone, such a curve crossed the legend above and
    # the footer below. Measure each curve's extent at the final layout and grow the y-limits until all
    # fit (a few passes, since growing the limits rescales where the nodes sit).
    # ROUTE A CURVE AROUND THE BOXES IT SPANS. An edge crossing more than one column passes the column
    # between, and with its bend fixed by the span alone it ran through a node box there whenever one sat
    # on its path: the box is drawn over the line, so the edge seemed to enter that node and leave it,
    # reading as a route through a mechanism the edge does not name. At the current layout, sample each such
    # curve in display space and keep the first bend whose curve meets no node box but its own two ends.
    rnd0 = fig.canvas.get_renderer()
    def crossings(s, rad):
        tr = ax.transData.transform
        (px0, py0), (px1, py1) = tr(s["p0"]), tr(s["p2"])
        cx, cy = (px0 + px1) / 2 + rad * (py1 - py0), (py0 + py1) / 2 - rad * (px1 - px0)
        tt = np.linspace(0.06, 0.94, 45)
        xs = (1 - tt) ** 2 * px0 + 2 * tt * (1 - tt) * cx + tt ** 2 * px1
        ys = (1 - tt) ** 2 * py0 + 2 * tt * (1 - tt) * cy + tt ** 2 * py1
        hit = []
        for n, t_art in node_artist.items():
            if n in (s["a"], s["b"]):
                continue
            # the box's own patch has no size until the figure is drawn, so take the text's extent and add the
            # box's padding (round,pad=0.35, in units of the font size)
            e = t_art.get_window_extent(rnd0)
            pad = 0.35 * t_art.get_fontsize() * fig.dpi / 72 + 3
            if np.any((xs > e.x0 - pad) & (xs < e.x1 + pad) & (ys > e.y0 - pad) & (ys < e.y1 + pad)):
                hit.append(n)
        return hit
    def route():
        for s in specs:
            if s["span"] <= 1:
                continue
            sign = 1 if s["rad0"] >= 0 else -1
            cands = [s["rad0"]] + [sign * r for r in (0.45, 0.6, 0.8)] + [-sign * r for r in (0.2, 0.32, 0.45, 0.6, 0.8)]
            s["rad"] = min(cands, key=lambda r: (len(crossings(s, r)), cands.index(r)))
    ts = np.linspace(0, 1, 41)
    def keep_inside():
        for _ in range(4):
            tr = ax.transData.transform
            bb = ax.get_window_extent()
            lo_px, hi_px = bb.y0, bb.y1
            for s in specs:
                (px0, py0), (px1, py1) = tr(s["p0"]), tr(s["p2"])
                cy = (py0 + py1) / 2 - s["rad"] * (px1 - px0)
                ys = (1 - ts) ** 2 * py0 + 2 * ts * (1 - ts) * cy + ts ** 2 * py1
                lo_px, hi_px = min(lo_px, ys.min()), max(hi_px, ys.max())
            y_lo, y_hi = ax.get_ylim()
            per_px = (y_hi - y_lo) / bb.height
            grow_lo, grow_hi = (bb.y0 - lo_px) * per_px, (hi_px - bb.y1) * per_px
            if grow_lo <= 1e-6 and grow_hi <= 1e-6:
                break
            ax.set_ylim(y_lo - max(grow_lo, 0) * 1.05, y_hi + max(grow_hi, 0) * 1.05)
    def unit_px():           # display pixels per data unit in y: the height one row of nodes gets
        y_lo, y_hi = ax.get_ylim()
        return ax.get_window_extent().height / (y_hi - y_lo)
    ylim0, unit0 = ax.get_ylim(), unit_px()
    for _ in range(2):       # growing the limits rescales the layout, so route again on the grown one
        route()
        keep_inside()
    # KEEP THE ROWS APART. keep_inside widens the y-limits on an axes of fixed height, so each row gets fewer
    # pixels; with many long curves the rows shrank below a two-line box's height and neighbouring boxes in
    # one column overlapped. A curve's bow is set by its horizontal span, so the room it needs beyond the
    # nodes is a fixed number of pixels: make the axes that many pixels taller than the nodes need at their
    # original row height, reset the limits to the nodes' own and fit the curves again.
    u_first = unit_px()
    for _ in range(3):
        u = unit_px()
        if u >= unit0 * 0.98:
            break
        y_lo, y_hi = ax.get_ylim()
        extra_px = ((y_hi - y_lo) - (ylim0[1] - ylim0[0])) * u
        h_px = ax.get_window_extent().height
        fig_h += (unit0 * (ylim0[1] - ylim0[0]) + extra_px - h_px) / fig.dpi
        fig.set_size_inches(fig.get_size_inches()[0], fig_h)
        fig.tight_layout(rect=(0, foot_in / fig_h, 1, 0.97 if a.title else 1))
        ax.set_ylim(*ylim0)
        route()
        keep_inside()
    row_growth = unit_px() / u_first
    for s in specs:
        s["crosses"], s["default_crosses"] = crossings(s, s["rad"]), crossings(s, s["rad0"])
        ax.annotate("", xy=s["p2"], xytext=s["p0"],
                    arrowprops=dict(arrowstyle="-|>", color=s["color"], lw=1.4 if s["gap"] else 0.9,
                                    ls="--" if s["gap"] else "-", mutation_scale=9, shrinkA=1, shrinkB=1,
                                    connectionstyle=f"arc3,rad={s['rad']}"), zorder=1)   # under the boxes
        if s["gap"]:
            gap_labels.append((s["p0"], s["p2"], s["rad"], s["meta"]["id"]))
    to_disp, to_data = ax.transData.transform, ax.transData.inverted().transform
    sx = abs(to_disp((1, 0))[0] - to_disp((0, 0))[0])           # display pixels per data unit, x and y
    sy = abs(to_disp((0, 1))[1] - to_disp((0, 0))[1])
    boxes = [(*to_disp(pos[n]), hw[n] * sx + 12, (0.16 + 0.09 * label_of(n, i).count("\n")) * sy + 8)
             for n, i in nodes.items()]                         # node boxes, padded by half a label
    rnd = fig.canvas.get_renderer()
    placed, label_xy, label_px, label_box, mid_box = [], {}, {}, {}, {}
    # An id hides another when their BOXES overlap, so the test is on boxes measured at the rendered size
    # (an id is several times wider than it is tall), padded by 2 pixels, not on how close their centres are.
    def box_at(x, y, w, h):
        return (x - w / 2 - 2, y - h / 2 - 2, x + w / 2 + 2, y + h / 2 + 2)
    def overlaps(b, q):
        return b[0] < q[2] and q[0] < b[2] and b[1] < q[3] and q[1] < b[3]
    def clear(x, y, w, h):
        b = box_at(x, y, w, h)
        return not (any(overlaps(b, q) for q in placed)
                    or any(abs(x - bx) < bw and abs(y - by) < bh for bx, by, bw, bh in boxes))
    for start, end, rad, gid in gap_labels:
        (px0, py0), (px1, py1) = to_disp(start), to_disp(end)
        cx, cy = (px0 + px1) / 2 + rad * (py1 - py0), (py0 + py1) / 2 - rad * (px1 - px0)   # arc3's control point
        def on_curve(t):                              # the quadratic Bezier arc3 draws
            return ((1 - t) ** 2 * px0 + 2 * t * (1 - t) * cx + t ** 2 * px1,
                    (1 - t) ** 2 * py0 + 2 * t * (1 - t) * cy + t ** 2 * py1)
        t_lab = ax.text(*to_data(on_curve(0.5)), gid, color=GAP, fontsize=8, fontweight="bold", ha="center",
                        va="center", bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"))
        ext = t_lab.get_window_extent(rnd)
        w, h = ext.width, ext.height
        # the midpoint, else the nearest point ALONG THE CURVE that hides no other id and no node
        ts = [0.5] + [0.5 + s * k * 0.04 for k in range(1, 10) for s in (-1, 1)]
        mx, my = next((xy for xy in map(on_curve, ts) if clear(*xy, w, h)), on_curve(0.5))
        t_lab.set_position(to_data((mx, my)))
        placed.append(box_at(mx, my, w, h))
        label_xy[gid] = [round(float(v), 4) for v in to_data((mx, my))]
        label_px[gid] = [round(float(mx), 1), round(float(my), 1)]
        label_box[gid] = [round(float(v), 1) for v in box_at(mx, my, w, h)]
        mid_box[gid] = [round(float(v), 1) for v in box_at(*on_curve(0.5), w, h)]
    layout_px = dict(axes_bottom_px=round(float(ax.get_window_extent(rnd).y0), 1),
                     lowest_node_px=round(float(min(t.get_window_extent(rnd).y0 for t in node_text)), 1),
                     footer_top_px=round(float(foot_text.get_window_extent(rnd).y1), 1) if foot_text else None,
                     footer_estimate_short_in=round(float(foot_short_in), 3),
                     row_growth=round(float(row_growth), 4))
    fig.canvas.draw()        # each node's box patch has its drawn size only after a draw
    node_box_px = {n: [round(float(v), 1) for v in (lambda e: (e.x0, e.y0, e.x1, e.y1))(
        t.get_bbox_patch().get_window_extent(rnd))] for n, t in node_artist.items()}
    node_col = {n: int(round(pos[n][0])) for n in nodes}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.out.with_suffix(".png"), bbox_inches="tight")
    routed = {(s["a"], s["rel"], s["b"]): s for s in specs}
    a.out.with_suffix(".json").write_text(json.dumps(dict(
        profile=profile, params=params, outputs=outputs, hops=a.hops, gap_files=[str(f) for f in a.gaps],
        nodes=[dict(id=n, **i) for n, i in nodes.items()],
        edges=[dict(source=x, relation=r, target=y, kind=k, style=style.get((x, r, y), "coupling"),
                    gap_id=m.get("id"), gap_source=m.get("source"),
                    rad=routed[(x, r, y)]["rad"] if (x, r, y) in routed else None,
                    crosses_boxes=routed[(x, r, y)]["crosses"] if (x, r, y) in routed else [],
                    default_crosses_boxes=routed[(x, r, y)]["default_crosses"] if (x, r, y) in routed else [])
               for x, r, y, k, m in edges],
        gap_label_xy=label_xy, gap_label_px=label_px, gap_label_box_px=label_box, gap_label_mid_box_px=mid_box,
        layout_px=layout_px, node_box_px=node_box_px, node_column=node_col,
        absent_named=[n for n in still]), indent=1))
    n_gap = sum(1 for e in edges if e[3] == "gap")
    print(f"{profile}: {len(nodes)} node(s), {len(edges) - n_gap} graph edge(s), {n_gap} gap edge(s) -> "
          f"{a.out.with_suffix('.png')}" + (f"; named but in neither graph nor gaps: {', '.join(still)}" if still else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

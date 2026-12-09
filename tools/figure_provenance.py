#!/usr/bin/env python3
"""Save a figure together with its provenance and a caption draft, in one call.

visibility: public

WHY. A figure's caption, script and data are written in the plotting step, by hand, after the
`savefig`. Figures that never pass through that step -- a batch job's outputs, a `--figures-only`
redraw, a script writing with `--out` into another folder -- arrived with none of it, and a label
naming the data's source ("EcoSIM (Phase 1 delta)") stayed wrong after an option made the script plot
another source, because nothing put the run's arguments beside the figure. This makes the right way
the default: whoever calls it, interactively or inside a job, gets

  * the PNG, STAMPED with its provenance as PNG text fields: `Source` (the script, repo-relative) and
    `A2MC-Provenance` (JSON: script, commit and whether the script differed from it, the command
    line, the parsed arguments, the inputs read and the data written);
  * a caption DRAFT `<name>.caption.md`, written only when the figure has no caption yet, carrying the
    same provenance with every argument listed, so a label can be checked against what was actually
    passed. Its first line is the draft marker; pre-commit check 36 (`tools/check_figure_captions.py`)
    refuses a caption that still carries it, so the finding sentence, what the figure shows and how
    to read it are written by a person before the figure can be committed.

An existing caption is never touched: a hand-written caption is the record, and a redraw does not
overwrite it.

    from tools.figure_provenance import save_figure
    save_figure(fig, out_dir / "R2c_arms_attribution.png", args=a,
                inputs=[a.ecosim_sens], data=[out_dir / "attribution_heatmap_data.csv"])

    python3 tools/figure_provenance.py <figure.png>     # print a figure's stamp

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import inspect
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAMP_KEY = "A2MC-Provenance"
DRAFT_MARKER = "<!-- caption-draft:"
_DRAFT_LINE = (DRAFT_MARKER + " write the bold finding sentence, what the figure shows and how to read it; "
               "check every label against the Arguments below; then delete this line -->")


def _rel(p, root: Path = ROOT) -> str:
    p = Path(p).resolve()
    try:
        return p.relative_to(root.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def _git(root: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                              timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _args_dict(args) -> dict:
    if args is None:
        return {}
    d = vars(args) if isinstance(args, argparse.Namespace) else dict(args)
    return {k: (v if isinstance(v, (bool, int, float, type(None))) else str(v)) for k, v in d.items()}


def provenance(script, args=None, inputs=(), data=(), root: Path = ROOT) -> dict:
    """The stamp for a figure made by `script` with these arguments, inputs and data."""
    rel = _rel(script, root)
    tracked = bool(_git(root, "ls-files", "--", rel))
    return {
        "script": rel,
        "commit": _git(root, "rev-parse", "--short", "HEAD"),
        "script_tracked": tracked,
        "script_modified_since_commit": tracked and bool(_git(root, "status", "--porcelain", "--", rel)),
        "command": " ".join([rel] + sys.argv[1:]),
        "arguments": _args_dict(args),
        "inputs": [_rel(p, root) for p in inputs],
        "data": [_rel(p, root) for p in data],
    }


def _figure_title(fig) -> str:
    st = getattr(fig, "_suptitle", None)
    if st is not None and st.get_text().strip():
        return " ".join(st.get_text().split())
    for ax in fig.get_axes():
        if ax.get_title().strip():
            return " ".join(ax.get_title().split())
    return ""


def caption_draft(png: Path, stamp: dict, title: str = "") -> str:
    """The caption draft for `png`: the draft marker, the figure, its title and its provenance."""
    lines = [_DRAFT_LINE, "", f"# {png.name}", "", f"![]({png.name})", ""]
    if title:
        lines += [f"**{title}**", ""]
    mod = (", not yet in git" if not stamp.get("script_tracked", True)
           else ", modified since that commit" if stamp["script_modified_since_commit"] else "")
    lines += ["**Provenance.**",
              f"- **Script:** `{stamp['script']}` (commit {stamp['commit'] or 'unknown'}{mod}).",
              f"- **Command:** `python {stamp['command']}`."]
    if stamp["arguments"]:
        lines.append("- **Arguments:**")
        lines += [f"  - `{k}` = `{v}`" for k, v in sorted(stamp["arguments"].items())]
    if stamp["inputs"]:
        lines.append("- **Inputs:** " + ", ".join(f"`{p}`" for p in stamp["inputs"]) + ".")
    if stamp["data"]:
        lines.append("- **Data:** " + ", ".join(f"`{p}`" for p in stamp["data"]) + ".")
    return "\n".join(lines) + "\n"


def caption_paths(png: Path) -> tuple[Path, Path]:
    return png.with_suffix(".caption.md"), png.with_name(png.stem + "_caption.md")


def caption_on_disk(png) -> Path | None:
    """The file on disk that captions `png` (sibling caption, or a folder note naming it), or None.

    The ON-DISK test, for the moments before anything is staged: a job's end and a turn's end.
    The commit-time test (`check_figure_captions.py`) reads the index instead.
    """
    png = Path(png)
    for c in caption_paths(png):
        if c.is_file():
            return c
    for n in ("NOTES.md", "README.md", "CAPTIONS.md"):
        note = png.parent / n
        if note.is_file() and png.name in note.read_text(errors="replace"):
            return note
    return None


def caption_state(png) -> str:
    """'captioned', 'draft' (a caption still carrying the draft marker) or 'missing'."""
    cap = caption_on_disk(png)
    if cap is None:
        return "missing"
    return "draft" if DRAFT_MARKER in cap.read_text(errors="replace") else "captioned"


def save_figure(fig, path, *, args=None, inputs=(), data=(), script=None, root: Path = ROOT, **savefig_kw):
    """Save `fig` to `path` (a .png) stamped with its provenance; draft its caption if it has none.

    `script` defaults to the CALLER's file, so a job running the script stamps the script, not this
    module. Returns (png_path, caption_path_or_None) -- the caption path only when a draft was written.
    """
    png = Path(path)
    if png.suffix.lower() != ".png":
        raise ValueError(f"save_figure writes PNG (its stamp is a PNG text field): {png}")
    if script is None:
        script = inspect.stack()[1].filename
    stamp = provenance(script, args, inputs, data, root)
    meta = {"Source": stamp["script"], STAMP_KEY: json.dumps(stamp, sort_keys=True)}
    meta.update(savefig_kw.pop("metadata", {}) or {})
    fig.savefig(png, metadata=meta, **savefig_kw)
    if any(c.exists() for c in caption_paths(png)):
        return png, None
    cap = caption_paths(png)[0]
    cap.write_text(caption_draft(png, stamp, _figure_title(fig)))
    return png, cap


def read_stamp(png) -> dict | None:
    """The figure's provenance stamp, or None when it carries none (or is not a readable PNG)."""
    try:
        from PIL import Image
        with Image.open(png) as im:
            raw = (getattr(im, "text", None) or im.info or {}).get(STAMP_KEY)
    except Exception:
        return None
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Print a figure's provenance stamp.")
    ap.add_argument("figures", nargs="+", type=Path)
    a = ap.parse_args(argv)
    rc = 0
    for f in a.figures:
        s = read_stamp(f)
        print(f"{f}: " + (json.dumps(s, indent=2, sort_keys=True) if s else "no provenance stamp"))
        rc |= s is None
    return rc


if __name__ == "__main__":
    sys.exit(main())

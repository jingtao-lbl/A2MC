#!/usr/bin/env python3
"""List the files and folders a model's sibling models have and it does not, across each model's own folders.

visibility: public

WHY. `tools/check_model_onboarding.py` checks the artifacts someone listed. A thing every sibling
model has and nobody listed is on no list, so a model can pass every row and still lack it: a model
was reported onboarded with no knowledge-graph page, which two siblings had. This tool makes the
comparison the lists cannot: it reduces each model's tracked files to model-neutral SHAPES and
reports each shape that enough siblings have and the model lacks.

WHAT IS COMPARED. For each adapter model (a package under `models/` that registers itself), the
tracked files under its own folders:

    models/<m>/                         docs/<m>-knowledge-base/      (two levels deep)
    use_cases/<Prefix>_template/        (three levels deep)           .claude/skills/<m>-*/
    memory/<m>/                         and any file under scripts/, tools/, tests/ or
    use_cases/TEMPLATE/ whose name carries the model's key

A path becomes a shape by replacing the model's key with `<m>`, its case prefix with `<M>`, and a
commit-like run of 7 to 12 hex digits with `<commit>`. `docs/ats-knowledge-base/graph_html/README.md`
and `docs/ecosim-knowledge-base/graph_html/README.md` are one shape.

WHAT IS REPORTED. A shape at least `--min-siblings` siblings have (default 2) and the model lacks.
It is a LIST TO READ, not a verdict: a model with no input deck has no example deck, and a shape
two models share can be their coincidence. Exit 0 always, unless `--strict`, which exits 1 when
anything is listed. What would make it wrong: it compares names, so a file a model keeps under
another name is reported as missing, and a file that exists and is empty is not.

    python3 tools/check_model_file_parity.py --model dvmdostem [--min-siblings 2] [--strict]
    python3 tools/check_model_file_parity.py                      # every adapter model

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import collections
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

_COMMIT = re.compile(r"(?<![0-9a-zA-Z])[0-9a-f]{7,12}(?![0-9a-zA-Z])")
NAMED_ROOTS = ("scripts/", "tools/", "tests/", "use_cases/TEMPLATE/")
DEPTH = {"docs": 4, "use_cases": 5}          # path components kept; deeper files collapse to their folder


def tracked_files(root=ROOT):
    out = subprocess.run(["git", "-C", root, "ls-files"], stdout=subprocess.PIPE, universal_newlines=True).stdout
    return [l for l in out.split("\n") if l]


def own_files(key, prefix, files):
    """The tracked files that belong to one model."""
    own_dirs = ("models/%s/" % key, "docs/%s-knowledge-base/" % key, "use_cases/%s_template/" % prefix,
                ".claude/skills/%s-" % key, "memory/%s/" % key)
    name = re.compile(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(key))
    mine = []
    for f in files:
        if f.startswith(own_dirs) or (f.startswith(NAMED_ROOTS) and name.search(os.path.basename(f))):
            mine.append(f)
    return mine


def shape(path, key, prefix):
    """A model-neutral form of one of the model's paths."""
    parts = path.split("/")
    keep = DEPTH.get(parts[0])
    if keep and len(parts) > keep:
        parts = parts[:keep - 1] + ["..."]            # a deep tree counts as its folder, not file by file
    s = "/".join(parts)
    s = s.replace("%s_template" % prefix, "<M>_template").replace(prefix, "<M>")
    s = re.sub(r"(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(key), "<m>", s)
    return _COMMIT.sub("<commit>", s)


def model_shapes(models, files):
    """{model key: set of shapes}, for {key: prefix}."""
    return {k: {shape(f, k, p) for f in own_files(k, p, files)} for k, p in models.items()}


def missing(target, shapes, min_siblings=2):
    """[(shape, [siblings that have it])] the target lacks, most widely held first."""
    held = collections.defaultdict(list)
    for k, ss in shapes.items():
        if k == target:
            continue
        for s in ss:
            held[s].append(k)
    rows = [(s, sorted(ks)) for s, ks in held.items() if len(ks) >= min_siblings and s not in shapes[target]]
    return sorted(rows, key=lambda r: (-len(r[1]), r[0]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", action="append", default=[], help="a model key (repeatable); default every adapter")
    ap.add_argument("--min-siblings", type=int, default=2, help="how many siblings must have a shape for it to be listed")
    ap.add_argument("--strict", action="store_true", help="exit 1 when anything is listed")
    a = ap.parse_args(argv)
    import check_model_onboarding as cmo
    keys = cmo.adapter_models(ROOT)
    models = {k: (cmo.model_prefix(k, ROOT) or k) for k in keys}
    unknown = [m for m in a.model if m not in models]
    if unknown:
        print("ERROR: not an adapter model: %s (known: %s)" % (", ".join(unknown), ", ".join(keys)), file=sys.stderr)
        return 2
    if len(models) < a.min_siblings + 1:
        print("nothing to compare: %d model(s), and a shape needs %d siblings" % (len(models), a.min_siblings))
        return 0
    shapes = model_shapes(models, tracked_files(ROOT))
    listed = 0
    for key in a.model or keys:
        rows = missing(key, shapes, a.min_siblings)
        print("%s: %d shape(s) at least %d sibling(s) have and it does not" % (key, len(rows), a.min_siblings))
        for s, ks in rows:
            print("  %-70s  %s" % (s, ", ".join(ks)))
        listed += len(rows)
    if listed:
        print("\nA list to read, not a verdict: for each line, either the model needs it, or say why it does not.")
    return 1 if (listed and a.strict) else 0


if __name__ == "__main__":
    sys.exit(main())

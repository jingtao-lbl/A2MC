#!/usr/bin/env python3
"""Copy an ecosys deck and set the rooting depth of named soil files and the N2-fixation flag of a plant-type file, editing bytes so each file keeps its line endings.

Two deck inputs that set a cell's plants apart and that the ecosys adapter does not write (it writes plant-type
parameter values only):

- **Rooting depth.** A soil file's maximum rooting layer `NJ` (header field 17) bounds root depth and uptake
  (`f77src/ecosys_core/grosub.f:5369`, `:6061`; `f77src/ecosys_core/uptake.f:95`, `:128`). Each soil file named in
  `--depth` gets the `NJ` whose layer bottom is nearest the given depth, and `NL1` (field 18) so that `NJ+NL1`
  stays what it was: the soil itself is unchanged, and layers below the roots keep their water, heat and organic
  matter. The model pairs layers across cells by index, so every soil file of a multi-cell deck has the same layer
  depths and a depth falls on one of them.
- **N2 fixation.** A plant-type file's `INTYP` (record 1, position 5): 0 none; 1, 2, 3 root-nodule symbiosis, rapid
  to slow; 4, 5, 6 canopy symbiosis with cyanobacteria, rapid to slow (the knowledge base's
  `02_inputs_and_initialization/plant_type_file.md`). A plant slot reads one plant-type file in every cell, so the
  flag is the same in every cell of a run: compare fixation settings across decks, not across cells.

With `--intyp`, one deck is made per value, named `<prefix><value>`, and the value is written even when it equals the
file's; without it, one deck named `<prefix>`. Both edits change the first line of a file only. Every other file is
copied unchanged, and each deck's `deck_manifest.json` records what changed.

Usage (from the repository root; source the case's site config first when making cases):
    python set_rooting_depth_and_fixation.py --deck <deck> --out <decks root> --prefix <deck name> \
        [--depth <soil file>=<m> ...] [--plant-file <plant-type file> --intyp <v> ...] \
        [--runscript runscript] [--run-root <runs dir> --case-prefix <name> [--cases-only]]
Author: Jing Tao with Claude Code
"""
import argparse
import importlib
import json
import os
import shutil
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models" / "ecosys").is_dir())
sys.path.insert(0, str(REPO))

NUI, NJ, NL1 = 15, 16, 17          # 0-based positions in a soil file's header record (fields 16, 17, 18)
INTYP_POSITION = 4                 # 0-based token of a plant-type file's record 1
INTYP_VALUES = range(0, 7)


def first_line(path: Path):
    """(the first line without its end, its end, the rest of the file), all bytes."""
    raw = path.read_bytes()
    first, sep, rest = raw.partition(b"\n")
    eol = b"\r" if first.endswith(b"\r") else b""
    return first[:len(first) - len(eol)], eol + sep, rest


def set_rooting_depth(path: Path, depth: float) -> dict:
    head, end, rest = first_line(path)
    fields = head.decode("ascii").split(",")
    bottoms = [float(v) for v in rest.split(b"\n", 1)[0].rstrip(b"\r").decode("ascii").split(",")]
    nui, nj, nl1 = int(fields[NUI]), int(fields[NJ]), int(fields[NL1])
    nm = nj + nl1
    if nui != 1 or nm != len(bottoms):
        raise SystemExit(f"{path.name}: NUI {nui}, NJ+NL1 {nm} against {len(bottoms)} layer depths")
    new_nj = min(range(1, nm + 1), key=lambda k: abs(bottoms[k - 1] - depth))
    fields[NJ], fields[NL1] = str(new_nj), str(nm - new_nj)
    path.write_bytes(",".join(fields).encode("ascii") + end + rest)
    return {"rooting_depth_m": depth, "NJ_before": nj, "NJ": new_nj, "NL1": nm - new_nj, "roots_to_m": bottoms[new_nj - 1]}


def set_intyp(path: Path, value: int) -> dict:
    head, end, rest = first_line(path)
    tokens = head.decode("ascii").split()
    if len(tokens) != 11:
        raise SystemExit(f"{path.name}: record 1 has {len(tokens)} values, not the 11 type flags of a plant-type file")
    before = tokens[INTYP_POSITION]
    tokens[INTYP_POSITION] = str(value)
    path.write_bytes(" ".join(tokens).encode("ascii") + end + rest)
    return {"INTYP_before": before, "INTYP": value, "record_1_after": " ".join(tokens)}


def make_deck(src: Path, out: Path, depths: dict, plant_file, intyp) -> dict:
    out.mkdir(parents=True, exist_ok=False)
    for p in src.iterdir():
        if p.is_file():
            shutil.copy2(p, out / p.name)
    manifest = {"from": str(src), "soil_files": {s: set_rooting_depth(out / s, d) for s, d in depths.items()}}
    if intyp is not None:
        manifest["plant_file"] = plant_file
        manifest.update(set_intyp(out / plant_file, intyp))
    (out / "deck_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--deck", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="the folder the decks are written in")
    ap.add_argument("--prefix", required=True, help="deck <prefix><value> per --intyp value, or <prefix> alone")
    ap.add_argument("--depth", nargs="+", default=[], help="<soil file>=<rooting depth in m>")
    ap.add_argument("--plant-file", default=None, help="the plant-type file whose INTYP --intyp sets")
    ap.add_argument("--intyp", type=int, nargs="+", default=None)
    ap.add_argument("--runscript", default="runscript")
    ap.add_argument("--run-root", type=Path, default=None)
    ap.add_argument("--case-prefix", default=None, help="case <case-prefix><deck name>; required with --run-root")
    ap.add_argument("--cases-only", action="store_true", help="the decks exist; only make the cases")
    a = ap.parse_args(argv)
    if a.intyp is not None and (not a.plant_file or any(v not in INTYP_VALUES for v in a.intyp)):
        raise SystemExit("--intyp needs --plant-file, and each value is 0 to 6")
    if not a.depth and a.intyp is None:
        raise SystemExit("nothing to set: give --depth, --intyp, or both")
    depths = {k: float(v) for k, v in (s.split("=") for s in a.depth)}
    decks = {v: a.out / f"{a.prefix}{v}" for v in a.intyp} if a.intyp is not None else {None: a.out / a.prefix}
    if not a.cases_only:
        for v, out in decks.items():
            print(f"{out.name}:", json.dumps(make_deck(a.deck, out, depths, a.plant_file, v)))
    if a.run_root:
        if os.environ.get("A2MC_MODEL") != "ecosys" or not a.case_prefix:
            raise SystemExit("--run-root needs --case-prefix and the case's site config sourced (A2MC_MODEL=ecosys)")
        importlib.import_module("models.ecosys")
        from models import registry
        backend = registry.get_model("ecosys")
        config = dict(os.environ, A2MC_OUTPUT_DIR=str(a.run_root))
        for out in decks.values():
            name = f"{a.case_prefix}{out.name}"
            case = backend.create_case(name, out, config)
            print(f"{name}: {case}  final output checked: "
                  f"outputs/{backend.final_output(case, config.get('A2MC_ECOSYS_RUNSCRIPT', a.runscript))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

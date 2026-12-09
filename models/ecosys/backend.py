"""ecosys backend: how a case is made, run, judged and read.

WHAT A CASE IS. A DECK directory: the runscript and every file it names (site, topography, soil,
weather, options, management, plant types, output control), in which the binary runs as

    ulimit -s unlimited; ecosys.x < <runscript>

The site config names the case's BASE deck (`A2MC_ECOSYS_BASE_DIR`, also `A2MC_BASE_PARAM_FILE`)
and the runscript in it (`A2MC_ECOSYS_RUNSCRIPT`). `models/ecosys/deck.py` reads the runscript.

PARAMETERS. The deck is ONE surface, "primary", as a PFLOTRAN deck is: the sampler, the
materializer and the list checks route every row of a deck to it. The canonical id's FORM picks
the file inside the deck (`resolve_address`, the one parser the writer, the reader and the
ensemble validator share):

    plant  <name>_<slot>                 VCMX_3: the plant-type file the first scene's
                                         plant-management file gives that slot, the same in every
                                         cell or refused
    site   <name>                        DTBLIG: a real scalar of the site file (records 1-4); the
                                         grid widths, text and integer flags are refused
    soil   <name>_<file>_L<a>[-<b>][_x]  SCNV_s056129_L1-4: layers a to b of that soil file's
                                         per-layer row; <file> `all` is every soil file the
                                         topography file names, `Lall` every layer the file reads;
                                         a trailing `_x` makes the value a FACTOR on each targeted
                                         base value (read as 1.0), refused where a base value is
                                         negative, the soil file's "unknown, estimate it" sentinel

A list row with a blank `pft` gives the bare site name; a soil row puts `<file>_L<a>[-<b>][_x]` in
`pft`. Do not mark a factor row `mode: multiplier`: that mode is the materializer's, for NetCDF
bases, and it refuses a deck. A value is changed in place in the case's copy of its file
(`parameter_parser.write_values`, bytes, so each file keeps its line endings); two ids writing the
same field of the same layer of one file are refused. A parameter list is drafted with one row per
plant slot, one row per site scalar, and one `all_Lall_x` factor row per soil field
(`list_rows_for_seed_parameter`).

THE VERDICT. Exit 0 is not enough. A case is COMPLETED when the run exited 0 and the last scene's
per-cell soil output file exists, holds a full year of daily rows (365 or 366, the model's
year being leap when divisible by 4, with no century rule), and holds no NaN: the model can
carry a NaN state for decades, writing every row and exiting 0.

OUTPUT. Text files, one per cell (and plant slot) per scene year, named
`<XX><YY><Z><YYYY><control file>.txt` (`output_parser.output_file_name`). A target names its tape
(the registry's name, e.g. `plant_daily_carbon`), its `cell` ([column, row]; required when the deck
has more than one), `pft` (the plant slot, or `pfts` to sum several; a plant tape with neither sums
every slot), and `year`. `extract_history_variables` keeps every cell, slot and year apart, and
`select_group_series` returns the target's year as a series indexed by day of year (position 0
unused), so a target's `window: [182, 243]` is days 182 to 243.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..base import ModelBackend, case_output_dir, exec_mode
from .deck import Runscript, parse_runscript, plant_slots, plant_type_file
from .output_parser import EcosysOutputParser, output_file_name, read_output_file, registry, tape_name
from .parameter_parser import EcosysParameterParser, records_of, write_values
from .spec import ECOSYS_SPEC

_ID = re.compile(r"^(.*)_(\d+)$")
_SOIL_ID = re.compile(r"^(?P<name>[^_]+)_(?P<file>.+)_L(?P<a>\d+|all)(?:-(?P<b>\d+))?(?P<x>_x)?$")
DAYS = 367                      # positions 0..366, position = day of year
SURFACE_KINDS = {"primary": ("plant_type", "site", "soil"), "secondary": ("site",), "tertiary": ("soil",)}


def runscript_name(config: Optional[Dict[str, Any]] = None) -> str:
    v = (config or {}).get("A2MC_ECOSYS_RUNSCRIPT") or os.environ.get("A2MC_ECOSYS_RUNSCRIPT")
    if not v:
        raise KeyError("A2MC_ECOSYS_RUNSCRIPT is not set: the site config names the runscript in the base deck")
    return v


def year_days(year: int) -> int:
    return 366 if year % 4 == 0 else 365


def split_id(canonical_id: str) -> Tuple[str, int]:
    m = _ID.match(canonical_id)
    if not m:
        raise KeyError(f"'{canonical_id}' is not <name>_<plant slot>, e.g. VCMX_3")
    return m.group(1), int(m.group(2))


# ---- addresses: which file, field and layers a canonical id writes ----

@dataclass(frozen=True)
class Target:
    """One value an id addresses: a deck file, its kind, a field, and a 1-based layer (None for a scalar)."""
    file: str
    kind: str
    field: str
    layer: Optional[int] = None

    @property
    def key(self) -> str:
        """The key `parameter_parser.write_values` takes for this value."""
        return self.field if self.layer is None else f"{self.field}_L{self.layer}"


@dataclass(frozen=True)
class Address:
    canonical_id: str
    kind: str                   # plant_type, site or soil
    field: str
    targets: Tuple[Target, ...]
    multiplier: bool = False


def soil_field_names() -> List[str]:
    """The soil file's per-layer rows, from the field map (rows 2 onward; none holds an underscore)."""
    return [r["fields"][0]["name"] for r in records_of("soil")[1:]]


def deck_runscript(deck: Path, rs_name: Optional[str] = None) -> str:
    """The runscript's name: the one given, a case's own marker, else the site config's."""
    if rs_name:
        return rs_name
    marker = Path(deck) / "ecosys_runscript.txt"
    return marker.read_text().strip() if marker.is_file() else runscript_name()


def soil_files(deck: Path, rs: Runscript) -> List[str]:
    """The soil files the topography file names, in order, each once."""
    topo = EcosysParameterParser().parse(Path(deck) / rs.topography, kind="topography")
    name = records_of("topography")[1]["fields"][0]["name"]
    out: List[str] = []
    for t in topo[name].tokens:
        if t.text not in out:
            out.append(t.text)
    return out


def resolve_address(deck: Path, canonical_id: str, rs_name: Optional[str] = None) -> Address:
    """The file, kind, field and layers a canonical id writes in a deck (see the module docstring).

    Raises KeyError when the id names nothing in the deck, ValueError when it names something
    that is not a sampled value (a vector, text, a flag, a soil file named `all`)."""
    deck = Path(deck)
    rs = parse_runscript(deck, deck_runscript(deck, rs_name))
    m = _SOIL_ID.match(canonical_id)
    if m and m.group("name") in soil_field_names():
        name = m.group("name")
        files = soil_files(deck, rs)
        if "all" in files:
            raise ValueError("the topography file names a soil file 'all', which the address `all` would shadow")
        if m.group("file") == "all":
            chosen = files
        elif m.group("file") in files:
            chosen = [m.group("file")]
        else:
            raise KeyError(f"'{canonical_id}': {m.group('file')} is not a soil file the topography file names {files}")
        targets = []
        for f in chosen:
            p = EcosysParameterParser().parse(deck / f, kind="soil")[name]
            n = len(p.tokens)
            if m.group("a") == "all":
                if m.group("b"):
                    raise KeyError(f"'{canonical_id}': Lall takes no upper layer")
                layers = range(1, n + 1)
            else:
                a = int(m.group("a"))
                b = int(m.group("b")) if m.group("b") else a
                if not 1 <= a <= b <= n:
                    raise KeyError(f"'{canonical_id}': layers {a}-{b} outside 1..{n} of {f}")
                layers = range(a, b + 1)
            if p.type != "real":
                raise ValueError(f"'{canonical_id}': {name} is a {p.type} row, not a sampled value")
            targets += [Target(f, "soil", name, k) for k in layers]
        return Address(canonical_id, "soil", name, tuple(targets), multiplier=bool(m.group("x")))
    m = _ID.match(canonical_id)
    if m:
        name, slot = m.group(1), int(m.group(2))
        f = plant_type_file(deck, rs, slot)
        if name not in EcosysParameterParser().parse(deck / f, kind="plant_type"):
            raise KeyError(f"'{canonical_id}': {name} is not a field of the plant-type file")
        return Address(canonical_id, "plant_type", name, (Target(f, "plant_type", name),))
    try:
        site = EcosysParameterParser().parse(deck / rs.site, kind="site")
    except (ValueError, OSError):
        site = {}                     # an unreadable site file holds no id: reported below as not found
    if canonical_id in site:
        p = site[canonical_id]
        if p.per_layer:
            raise ValueError(f"'{canonical_id}' is a vector of the site file (one value per column or row), not a scalar")
        if p.type != "real":
            raise ValueError(f"'{canonical_id}' is {'an' if p.type[0] in 'aeiou' else 'a'} {p.type} field "
                             f"of the site file (a flag or a name), not a sampled value")
        return Address(canonical_id, "site", canonical_id, (Target(rs.site, "site", canonical_id),))
    raise KeyError(f"'{canonical_id}' is not a plant id <name>_<slot>, a site field, or a soil id "
                   f"<name>_<file>_L<a>[-<b>][_x] of this deck")


def address_values(deck: Path, address: Address) -> List[float]:
    """The value each target of an address holds in a deck, in target order."""
    parsed: Dict[Tuple[str, str], Dict[str, Any]] = {}
    out = []
    for t in address.targets:
        if (t.file, t.kind) not in parsed:
            parsed[(t.file, t.kind)] = EcosysParameterParser().parse(Path(deck) / t.file, kind=t.kind)
        p = parsed[(t.file, t.kind)][t.field]
        out.append(float(p.values[(t.layer or 1) - 1]))
    return out


def check_surface(address: Address, surface: str) -> None:
    if surface not in SURFACE_KINDS:
        raise ValueError(f"the ecosys deck is one surface; '{surface}' is not primary, secondary (site) or tertiary (soil)")
    if address.kind not in SURFACE_KINDS[surface]:
        raise ValueError(f"'{address.canonical_id}' is a {address.kind} id; surface '{surface}' takes "
                         f"{'/'.join(SURFACE_KINDS[surface])} ids only")


def edits_by_file(base: Path, modifications: Dict[str, Any], surface: str = "primary",
                  rs_name: Optional[str] = None) -> Dict[Tuple[str, str], Dict[str, float]]:
    """{(file, kind): {write_values key: value}} for a set of edits, a factor resolved against the
    base deck's values. Refuses two ids writing one value, and a factor on a negative base value."""
    seen: Dict[Tuple[str, str, Optional[int]], str] = {}
    out: Dict[Tuple[str, str], Dict[str, float]] = {}
    for cid, value in modifications.items():
        a = resolve_address(base, cid, rs_name)
        check_surface(a, surface)
        base_vals = address_values(base, a) if a.multiplier else [None] * len(a.targets)
        if a.multiplier:
            neg = [t.key + f" of {t.file}" for t, v in zip(a.targets, base_vals) if v < 0]
            if neg:
                raise ValueError(f"'{cid}' is a factor, and {neg[:3]} hold a negative value, the soil file's "
                                 f"'unknown, the model estimates it' sentinel: write an absolute value instead")
        for t, bv in zip(a.targets, base_vals):
            key = (t.file, t.field, t.layer)
            if key in seen:
                raise ValueError(f"'{cid}' and '{seen[key]}' both write {t.key} of {t.file}")
            seen[key] = cid
            out.setdefault((t.file, t.kind), {})[t.key] = float(value) * bv if a.multiplier else float(value)
    return out


class EcosysBackend(ModelBackend):
    spec = ECOSYS_SPEC

    # The fields of a target this backend reads beyond the shared ones (the last group, `daily_series`'s).
    TARGET_FIELDS = ("tape", "cell", "year", "pfts",
                     "years", "combine", "metric", "sim_scale", "sim_offset", "obs_scale", "censored_beyond")

    # Derived reductions this backend owns (dispatched by tools/model_evaluate_case.reduce_target).
    MODEL_REDUCES = frozenset({"daily_series"})
    _SERIES_METRICS = ("nrmse", "rmse", "mae", "kge", "kge_rescaled", "nse")

    def __init__(self):
        self._meta: Dict[str, Dict[str, Any]] = {}     # variable -> years, cells, kind of the last extract

    # ---- parsing ----
    def parse_parameters(self, param_file: Path) -> Dict[str, Any]:
        return EcosysParameterParser().parse(param_file)

    def parse_outputs(self, output_cdl: Path) -> Dict[str, Any]:
        return EcosysOutputParser().parse(output_cdl)

    def knowledge_base_name(self, list_name: str) -> str:
        """The knowledge base keys a parameter by its Fortran name: a soil id's file and layers and
        a plant id's slot are dropped, and a site name is already bare."""
        m = _SOIL_ID.match(list_name)
        if m and m.group("name") in soil_field_names():
            return m.group("name")
        m = _ID.match(list_name)
        return m.group(1) if m else list_name

    def _plant_file(self, deck: Path, slot: int, config: Optional[Dict[str, Any]] = None) -> Path:
        rs = parse_runscript(deck, runscript_name(config))
        return Path(deck) / plant_type_file(deck, rs, slot)

    def read_list_value(self, param_file: Path, canonical_id: str, surface: str = "primary") -> float:
        """The value an id addresses in a deck: a factor id reads 1.0 (refused over a negative base
        value), and a soil range whose layers differ is refused, since it has no one value."""
        a = resolve_address(Path(param_file), canonical_id)
        check_surface(a, surface)
        vals = address_values(Path(param_file), a)
        if a.multiplier:
            neg = [t.key + f" of {t.file}" for t, v in zip(a.targets, vals) if v < 0]
            if neg:
                raise ValueError(f"'{canonical_id}' is a factor over {neg[:3]}, which hold the 'unknown' sentinel")
            return 1.0
        distinct = sorted(set(vals))
        if len(distinct) != 1:
            raise ValueError(f"'{canonical_id}' resolves to several values that differ, {distinct[:4]}: "
                             f"sample it as a factor (`_x`) or address one value")
        return distinct[0]

    def list_rows_for_seed_parameter(self, seed_name, seed_meta, files, groups=None):
        """The parameter-list rows of `seed_name` in the base deck, a directory.

        A plant-type field: one row per plant slot of the first scene's plant-management file,
        `pft` the slot and `value` that slot's file's value; `groups` restricts the slots. A real
        scalar of the site file: one row, `pft` blank. A per-layer soil row: one factor row,
        `pft` `all_Lall_x`, value 1.0, which scales every layer of every soil file, offered only
        when no layer holds a negative value (the model-estimated sentinel). A text field and an
        integer type flag get no row: a flag selects a process rather than scaling one.
        """
        deck = files.get("primary")
        if deck is None:
            raise LookupError("no primary base deck was supplied")
        deck = Path(deck)
        if not deck.is_dir():
            raise LookupError(f"{deck} is not a deck directory: the ecosys base is a deck (A2MC_ECOSYS_BASE_DIR)")
        rs = parse_runscript(deck, runscript_name())
        n_slots = max((len(s) for s in plant_slots(deck, rs.scenes[0].plant_management).values()), default=0)
        if n_slots == 0:
            raise LookupError(f"the first scene's plant-management file '{rs.scenes[0].plant_management}' plants nothing")
        slots = [int(g) for g in groups] if groups else list(range(1, n_slots + 1))
        bad = [s for s in slots if not 1 <= s <= n_slots]
        if bad:
            raise LookupError(f"plant slot(s) {bad} outside 1..{n_slots}")
        if EcosysParameterParser().parse(self._plant_file(deck, slots[0]), kind="plant_type").get(seed_name) is None:
            other = self._site_or_soil_rows(deck, rs, seed_name)
            if other is not None:
                return other
        rows, why = [], []
        for slot in slots:
            f = self._plant_file(deck, slot)
            rec = EcosysParameterParser().parse(f, kind="plant_type").get(seed_name)
            if rec is None:
                why.append(f"slot {slot}: not a field of {f.name}")
                continue
            if rec.type != "real":
                raise LookupError(f"{'an' if rec.type[0] in 'aeiou' else 'a'} {rec.type} field of the "
                                  f"plant-type file, not a sampled value")
            if rec.value != rec.value:
                why.append(f"slot {slot}: {f.name} holds no number for it")
                continue
            rows.append({"name": seed_name, "pft": str(slot), "surface": "primary", "value": rec.value,
                         "units": rec.units or "", "description": f"{rec.meaning} (slot {slot}: {f.name})".strip()})
        if not rows:
            raise LookupError("; ".join(why) if why else "no plant slot holds it")
        return rows

    def _site_or_soil_rows(self, deck: Path, rs: Runscript, seed_name: str):
        """The row of a site scalar or the factor row of a soil field, None when it is neither.
        Raises LookupError for a site or soil field that cannot be sampled, with the reason."""
        try:
            site = EcosysParameterParser().parse(deck / rs.site, kind="site")
        except (ValueError, OSError):
            site = {}
        if seed_name in site:
            try:
                resolve_address(deck, seed_name)          # refuses a vector, text or a flag
            except (KeyError, ValueError) as e:
                raise LookupError(str(e)) from None
            p = site[seed_name]
            return [{"name": seed_name, "pft": "", "surface": "primary", "value": float(p.value),
                     "units": p.units or "", "description": f"{p.meaning} (site file {rs.site})".replace(",", ";")}]
        if seed_name not in soil_field_names():
            return None
        try:
            names = soil_files(deck, rs)
        except (ValueError, OSError, KeyError):
            return None
        a = resolve_address(deck, f"{seed_name}_all_Lall_x")
        vals = address_values(deck, a)
        neg = sorted({t.file for t, v in zip(a.targets, vals) if v < 0})
        if neg:
            raise LookupError(f"a soil row holding the 'unknown, the model estimates it' sentinel (a negative "
                              f"value) in {neg}; write absolute values into the base deck before sampling it")
        meaning = next(r["fields"][0].get("meaning", "") for r in records_of("soil")[1:]
                       if r["fields"][0]["name"] == seed_name)
        units = next(r["fields"][0].get("units") or "" for r in records_of("soil")[1:]
                     if r["fields"][0]["name"] == seed_name)
        return [{"name": seed_name, "pft": "all_Lall_x", "surface": "primary", "value": 1.0, "units": "factor",
                 "description": (f"factor on every layer of every soil file ({' '.join(names)}) of {meaning} "
                                 f"({units})").replace(",", ";")}]

    # ---- the deck ----
    def write_parameter_file(self, base_param_file: Path, modifications: Dict[str, Any],
                             output_path: Path, surface: str = "primary") -> None:
        """Copy the base deck to `output_path` and write each edit into the file its id addresses:
        a plant-type file, the site file or a soil file (`resolve_address`). Surface `primary` takes
        every id; `secondary` site ids only and `tertiary` soil ids only."""
        if surface not in SURFACE_KINDS:
            raise NotImplementedError(f"the ecosys deck is one surface; got '{surface}'")
        base, out = Path(base_param_file), Path(output_path)
        if not base.is_dir():
            raise FileNotFoundError(f"the base deck {base} is not a directory")
        by_file = edits_by_file(base, modifications, surface)    # resolved and checked before anything is copied
        if base.resolve() != out.resolve():
            shutil.copytree(base, out, dirs_exist_ok=True, ignore=shutil.ignore_patterns("outputs", "*.log"))
        for (f, kind), edits in by_file.items():
            write_values(out / f, edits, out / f, kind=kind)

    # ---- a case ----
    def create_case(self, case_name: str, param_file: Path, config: Dict[str, Any], **_unused) -> Path:
        """Make `A2MC_OUTPUT_DIR/<case_name>`: a copy of the (perturbed) deck and its `submit.sh`."""
        case_dir = case_output_dir(config, case_name)
        binary = self.concept(config, "BINARY")
        if not binary:
            raise KeyError("the site config does not set A2MC_ECOSYS_BINARY")
        rs_name = runscript_name(config)
        src = Path(param_file)
        if not (src / rs_name).is_file():
            raise FileNotFoundError(f"{src} holds no runscript {rs_name}")
        case_dir.mkdir(parents=True, exist_ok=True)
        if src.resolve() != case_dir.resolve():
            shutil.copytree(src, case_dir, dirs_exist_ok=True, ignore=shutil.ignore_patterns("outputs", "*.log"))
            if src.resolve().parent == case_dir.resolve():
                # the materializer writes the edited deck to <case>/<deck name>: one deck per case,
                # not two, since a deck is hundreds of files on a file system counted in inodes
                shutil.rmtree(src)
        final = self.final_output(case_dir, rs_name)
        tmpl = self.concept(config, "RUNTEMPLATE")
        if not tmpl:
            raise KeyError("the site config does not set A2MC_ECOSYS_RUNTEMPLATE")
        submit = case_dir / "submit.sh"
        submit.write_text(self._render_template(Path(tmpl).read_text(), case_name, case_dir, binary, rs_name,
                                                final, config))
        submit.chmod(0o755)
        (case_dir / "ecosys_runscript.txt").write_text(rs_name + "\n")
        return case_dir

    @staticmethod
    def final_output(deck: Path, rs_name: str) -> str:
        """The first cell's soil file of the last scene, for the first daily output entry switched on."""
        rs = parse_runscript(deck, rs_name)
        last = rs.scenes[-1]
        for entry in range(6, 11):
            ctl = last.outputs[entry - 1]
            if ctl.upper() != "NO" and last.year is not None:
                c, r = rs.cells[0]
                return output_file_name(c, r, 0, last.year, ctl)
        raise ValueError(f"{rs_name}: the last scene writes no daily output, so the run cannot be judged")

    def _render_template(self, tmpl: str, case_name: str, case_dir: Path, binary: str, rs_name: str,
                         final: str, config: Dict[str, Any]) -> str:
        subs = {
            "CASE_NAME": case_name,
            "ACCOUNT": config.get("A2MC_HPC_ACCOUNT", ""),
            "QUEUE": config.get("A2MC_HPC_QUEUE", "shared"),
            "WALLTIME": config.get("A2MC_HPC_WALLTIME", ""),
            "OUTPUT_DIR": str(case_dir),
            "MODEL_BINARY": binary,
            "RUNSCRIPT": rs_name,
            "FINAL_OUTPUT": final,
            "MODULES": self.concept(config, "MODULES", "# none: built with the system GNU compilers"),
            "PRE_RUN_HOOK": self.concept(config, "PRE_RUN_HOOK", "# (none)"),
            "POST_RUN_HOOK": self.concept(config, "POST_RUN_HOOK", "# (none)"),
        }
        if "#SBATCH" in tmpl:
            empty = sorted(k for k in ("ACCOUNT", "WALLTIME") if not str(subs[k]).strip())
            if empty:
                raise KeyError(f"the run template needs {empty} from the site config (A2MC_HPC_ACCOUNT, A2MC_HPC_WALLTIME)")
        unfilled = sorted(k for k, v in subs.items() if re.fullmatch(r"<[^<>]+>", str(v).strip()))
        if unfilled:
            raise ValueError(f"the site config still holds template placeholders for {unfilled}")
        out = tmpl
        for k, v in subs.items():
            out = out.replace("{{" + k + "}}", str(v))
        left = sorted(set(re.findall(r"\{\{([A-Z_]+)\}\}", out)))
        if left:
            raise KeyError(f"run template placeholders left unfilled: {left}")
        return out

    def submit_ensemble(self, case_paths: List[Path], config: Dict[str, Any]) -> List[str]:
        """Submit each case's `submit.sh` by `A2MC_EXEC_MODE`: 'hpc' with sbatch, 'local' on this machine."""
        mode = exec_mode(config)
        job_ids: List[str] = []
        for case_dir in case_paths:
            script = Path(case_dir) / "submit.sh"
            if mode == "hpc":
                out = subprocess.run(["sbatch", "--parsable", str(script)], capture_output=True, text=True,
                                     cwd=str(case_dir))
                jid = out.stdout.strip().split(";")[0]
                if jid:
                    (Path(case_dir) / "job_id.txt").write_text(jid + "\n")
                job_ids.append(jid or f"submit-error:{case_dir}")
            else:
                proc = subprocess.Popen(["bash", str(script)], cwd=str(case_dir))
                job_ids.append(f"local:{proc.pid}")
        return job_ids

    # ---- the verdict ----
    def check_case_status(self, case_path: Path) -> str:
        case_path = Path(case_path)
        if (case_path / "A2MC_FAILED").exists():
            return "FAILED"
        if (case_path / "A2MC_COMPLETED").exists():
            return "COMPLETED" if self.ran_to_the_end(case_path) else "FAILED"
        return "RUNNING" if (case_path / "A2MC_STARTED").exists() else "PENDING"

    def ran_to_the_end(self, case_path: Path) -> bool:
        """The last scene's first-cell soil file holds a full year of daily rows, and no NaN."""
        case_path = Path(case_path)
        marker = case_path / "ecosys_runscript.txt"
        rs_name = marker.read_text().strip() if marker.is_file() else runscript_name()
        f = case_path / "outputs" / self.final_output(case_path, rs_name)
        if not f.is_file():
            return False
        year = parse_runscript(case_path, rs_name).scenes[-1].year
        _, rows = read_output_file(f)
        if len(rows) != year_days(int(year)):
            return False
        return not any(isinstance(v, float) and v != v for row in rows for v in row.values())

    # ---- output ----
    def extract_history_variables(self, case_path: Path, variables: List[str],
                                  time_range: Optional[tuple] = None, tape: str = "h0") -> Dict[str, Any]:
        """{variable: array (year, day of year 0..366, cell, slot)} for one tape, NaN where no row.
        Slot 0 is the soil file; slots 1..5 the plant slots. `time_range` is unused: a target picks
        its year and its days."""
        import numpy as np
        case_path = Path(case_path)
        reg = registry()
        if tape not in reg["tapes"]:
            raise KeyError(f"tape '{tape}' is not in the output registry; an ecosys target names one of "
                           f"{sorted(reg['tapes'])}, e.g. plant_daily_carbon")
        t = reg["tapes"][tape]
        if t["resolution"] != "daily":
            raise NotImplementedError(f"tape '{tape}' is {t['resolution']}; reading hourly tapes is not implemented")
        entry, kind = int(t["runscript_output_control_entry"]), t["kind"]
        marker = case_path / "ecosys_runscript.txt"
        rs: Runscript = parse_runscript(case_path, marker.read_text().strip() if marker.is_file() else runscript_name())
        scenes = [s for s in rs.scenes if s.year is not None and s.outputs[entry - 1].upper() != "NO"]
        years = sorted({s.year for s in scenes})
        cells = rs.cells
        slots = [0] if kind == "soil" else [1, 2, 3, 4, 5]
        out = {v: np.full((len(years), DAYS, len(cells), 6), np.nan) for v in variables}
        for s in scenes:
            yi = years.index(s.year)
            for ci, (c, r) in enumerate(cells):
                for z in slots:
                    f = case_path / "outputs" / output_file_name(c, r, z, s.year, s.outputs[entry - 1])
                    if not f.is_file():
                        continue
                    header, rows = read_output_file(f)
                    missing = [v for v in variables if v not in header]
                    if missing:
                        raise KeyError(f"{f.name} has no column {missing}: switch it on in the control file "
                                       f"'{s.outputs[entry - 1]}'")
                    for row in rows:
                        d = int(round(row["DOY"]))
                        for v in variables:
                            out[v][yi, d, ci, z] = row[v]
        for v in variables:
            self._meta[v] = {"years": years, "cells": cells, "kind": kind}
        out["time"] = np.array(years)
        return out

    def select_group_series(self, data: Any, target: Dict[str, Any]) -> Any:
        """The target's year as a (367,) series by day of year: one cell, one plant slot, or a sum."""
        import numpy as np
        arr = np.asarray(data, dtype=float)
        var = target.get("variable", "<variable>")
        meta = self._meta.get(var)
        if meta is None or arr.ndim != 4:
            raise ValueError(f"{var}: extract it with this backend first")
        years, cells, kind = meta["years"], meta["cells"], meta["kind"]
        year = target.get("year")
        if year is None:
            if len(years) != 1:
                raise KeyError(f"{var}: the run has {len(years)} years; the target must name its `year`")
            year = years[0]
        if int(year) not in years:
            raise KeyError(f"{var}: year {year} is not in the run's output years {years[0]}..{years[-1]}")
        cell = target.get("cell")
        if cell is None:
            if len(cells) != 1:
                raise KeyError(f"{var}: the deck has {len(cells)} grid cells; the target must name its `cell` [column, row]")
            cell = cells[0]
        cell = tuple(int(x) for x in cell)
        if cell not in cells:
            raise KeyError(f"{var}: cell {list(cell)} is not in the deck's grid {[list(c) for c in cells]}")
        sub = arr[years.index(int(year)), :, cells.index(cell), :]
        if kind == "soil":
            return sub[:, 0]
        pft, pfts = target.get("pft"), target.get("pfts")
        if pft not in (None, "", "all") and pfts is not None:
            raise KeyError(f"{var}: the target names both `pft` and `pfts`; give one")
        if pft not in (None, "", "all"):
            n = int(pft)
            if not 1 <= n <= 5:
                raise IndexError(f"{var}: plant slot {n} is outside 1..5")
            return sub[:, n]
        chosen = [int(n) for n in (pfts if isinstance(pfts, (list, tuple)) else [pfts])] if pfts is not None else [1, 2, 3, 4, 5]
        block = sub[:, chosen]
        summed = np.nansum(block, axis=1)
        summed[np.all(np.isnan(block), axis=1)] = np.nan
        return summed

    # ---- a daily series scored against a measured one ----
    def reduce_derived(self, extracted: Dict[str, Any], target: Dict[str, Any], how: str) -> float:
        """``daily_series``: ``1 + cost`` of a whole daily series against a measured one, for a target
        declaring the SENTINEL ``observed: 1.0``, so the shared relative-error aggregation recovers the
        cost exactly (the convention of ATS's ``discharge_series`` and PFLOTRAN's ``outflow_flux``)."""
        if how == "daily_series":
            return 1.0 + self.daily_series_metrics(extracted, target)["cost"]
        return super().reduce_derived(extracted, target, how)

    def daily_series(self, extracted: Dict[str, Any], target: Dict[str, Any]) -> Dict[str, Any]:
        """A simulated daily series aligned by calendar date to a measured one, both in the measured unit.

        Returns `days` (the measured days in the window, every one covered by the run), `simulated`,
        `observed` and `censored` (arrays on those days) and `simulated_all` (every simulated day), so
        a figure draws exactly what `daily_series_metrics` scores. Target fields:

            variable             one column of the target's `tape`, or a list of columns with `combine`
            combine              mean or sum, for a list (soil temperature: the mean of
                                 TMAX_SOIL_<k> and TMIN_SOIL_<k>, there being no daily mean column)
            tape, cell, pft/pfts as for every ecosys target
            years                the scene years to read (default every year the run wrote)
            window               [first, last] ISO dates, inclusive
            observed_series_file CSV `date,value[,censored]`, ISO dates; a censored row's value is the
                                 instrument's limit (tools/cost_functions.py, `censored_matches`)
            censored_beyond      below or above: required when any day in the window is censored
            sim_scale, sim_offset  simulated = column * sim_scale + sim_offset (default 1, 0): a sign
                                 or a unit, e.g. -1 for WTR_TBL (negative downward) against well depths
            obs_scale            observed = value * obs_scale (default 1), e.g. 0.01 for percent
            metric               nrmse (default), rmse, mae, kge, kge_rescaled or nse

        A column whose registry `semantics` is `cumulative_year_resetting` (a running total reset on
        day 1, such as CO2_FLUX in g C m-2) is differenced to its daily value, day 1 being its own;
        `cumulative_run` is differenced across years. The registry decides, not the target.
        Refused, not scored: a measured day in the window the run does not cover, a year where the
        model's leap rule (every fourth year) and the calendar's disagree, an unknown field value.
        """
        import csv
        import datetime as _dt
        import numpy as np

        name = target.get("name", target.get("variable"))
        missing = [k for k in ("variable", "observed_series_file", "window") if k not in target]
        if missing:
            raise ValueError(f"target {name!r}: reduce 'daily_series' needs {missing}")
        variables = target["variable"] if isinstance(target["variable"], (list, tuple)) else [target["variable"]]
        combine = target.get("combine")
        if len(variables) > 1 and combine not in ("mean", "sum"):
            raise ValueError(f"target {name!r}: {len(variables)} variables need `combine` mean or sum")
        tape = target.get("tape")
        reg = registry()["tapes"]
        if tape not in reg:
            raise KeyError(f"target {name!r}: tape {tape!r} is not in the output registry")
        semantics = {c["name"]: c.get("semantics") for c in reg[tape]["columns"]}

        per_var = []
        for v in variables:
            if v not in extracted:
                raise KeyError(f"target {name!r}: {v} not in the extracted series {sorted(extracted)}")
            years = self._meta[v]["years"]
            want = [int(y) for y in target.get("years", years)]
            absent = [y for y in want if y not in years]
            if absent:
                raise KeyError(f"target {name!r}: years {absent} not in the run's output years {years}")
            sem = semantics.get(v)
            vals: Dict[Any, float] = {}
            carry = None
            for y in want:
                if (y % 4 == 0) != (y % 400 == 0 or (y % 4 == 0 and y % 100 != 0)):
                    raise ValueError(f"target {name!r}: in {y} the model's leap rule (every fourth year) and "
                                     f"the calendar's disagree; a day-of-year has no date")
                s = np.asarray(self.select_group_series(extracted[v], dict(target, variable=v, year=y)), float)
                n = year_days(y)
                for d in range(1, n + 1):
                    x = s[d]
                    if sem == "cumulative_year_resetting":
                        x = x if d == 1 else x - s[d - 1]
                    elif sem == "cumulative_run":
                        prev = s[d - 1] if d > 1 else carry
                        x = np.nan if prev is None else x - prev
                    vals[_dt.date(y, 1, 1) + _dt.timedelta(days=d - 1)] = float(x)
                carry = s[n]
            per_var.append(vals)
        common = set.intersection(*(set(p) for p in per_var))
        stack = {d: [p[d] for p in per_var] for d in common}
        f = np.mean if combine == "mean" else np.sum      # a missing column leaves the day uncovered
        scale, offset = float(target.get("sim_scale", 1.0)), float(target.get("sim_offset", 0.0))
        sim = {d: float(f(x) if len(x) > 1 else x[0]) * scale + offset for d, x in stack.items()}

        path = Path(target["observed_series_file"])
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[2] / path
        oscale = float(target.get("obs_scale", 1.0))
        obs, cen = {}, {}
        with open(path, newline="") as fh:
            for row in csv.reader(fh):
                try:
                    d = _dt.date.fromisoformat(row[0].strip())
                    value = float(row[1]) * oscale
                except (ValueError, IndexError):
                    continue                                   # a header or a blank value
                obs[d] = value
                cen[d] = len(row) > 2 and row[2].strip().lower() in ("1", "true", "yes", "t", "y")
        lo, hi = (_dt.date.fromisoformat(str(x)) for x in target["window"])
        days = sorted(d for d in obs if lo <= d <= hi and np.isfinite(obs[d]))
        if not days:
            raise ValueError(f"target {name!r}: no measured day in {lo}..{hi} in {path.name}")
        uncovered = [d for d in days if d not in sim or not np.isfinite(sim[d])]
        if uncovered:
            raise ValueError(f"target {name!r}: the run does not cover {len(uncovered)} measured day(s) in the "
                             f"window, first {uncovered[0]}; a truncated or misaligned run is refused, not scored")
        censored = np.array([cen[d] for d in days], dtype=bool)
        if censored.any() and target.get("censored_beyond") not in ("below", "above"):
            raise ValueError(f"target {name!r}: {int(censored.sum())} censored day(s) in the window and no "
                             f"`censored_beyond` (below or above the instrument's limit)")
        return {"days": days, "simulated": np.array([sim[d] for d in days]),
                "observed": np.array([obs[d] for d in days]), "censored": censored, "simulated_all": sim}

    def daily_series_metrics(self, extracted: Dict[str, Any], target: Dict[str, Any]) -> Dict[str, Any]:
        """Every reported metric of `daily_series`, and the cost of the target's own `metric`
        (nrmse by default); censored days scored by `tools.cost_functions.censored_cost`."""
        from tools.cost_functions import censored_cost, to_cost

        name = target.get("name", target.get("variable"))
        metric = target.get("metric", "nrmse")
        if metric not in self._SERIES_METRICS:
            raise ValueError(f"target {name!r}: metric {metric!r} is not one of {list(self._SERIES_METRICS)}")
        al = self.daily_series(extracted, target)
        beyond = target.get("censored_beyond") or "below"     # inert when no day is censored
        out = {m: censored_cost(al["simulated"], al["observed"], al["censored"], beyond, method=m).value
               for m in self._SERIES_METRICS}
        days = al["days"]
        out.update(n=len(days), n_censored=int(al["censored"].sum()), first=str(days[0]), last=str(days[-1]),
                   metric=metric, cost=to_cost(out[metric], metric))
        return out

    def list_diagnostic_tools(self) -> List[Path]:
        return []

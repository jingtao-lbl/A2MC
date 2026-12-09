"""DVM-DOS-TEM backend: how a case is made, run, judged and read.

WHAT A CASE IS. One workspace holding `config/` (`config.js`, `output_spec.csv`),
`parameters/` (the eight `cmt_*.txt` files) and `run-mask.nc`, in which the binary is run:

    dvmdostem <run arguments> --force-cmt <community type>

The run arguments are the years of the model's five stages and its log level, as the case's site
config gives them (`A2MC_DVMDOSTEM_RUN_ARGS`, for example `-p 100 -e 1000 -s 0 -t 0 -n 0 -l fatal`).
A case is made from a BASE workspace the case prepared once with the model's own tools
(`pyddt-swd`, `pyddt-runmask`, `pyddt-outspec`): `A2MC_BASE_PARAM_FILE` names its `parameters/`
folder, and `config/` and `run-mask.nc` are taken from beside it.

THE PARAMETER FILE IS A FOLDER. `write_parameter_file(base, edits, out)` copies the eight files
from `base` to `out` and changes each edited value in place (`parameter_parser.write_values`),
because the model reads a community-type block by position. A canonical id is the name as written
in the file, with `_<n>` for a per-plant-type value, n from 1 to 10 for PFT0 to PFT9:
`cmax_1`, `cfall(0)_3`, `kdcrawc`. One edit brings others with it: a sampled root share `cpartr`
also sets that plant type's stem share and initial vegetation carbon, which the model requires to
agree (`allocation.py`); `cpartl` and `cpartw` cannot be sampled.

OUTPUT is one NetCDF file per variable, `<Name>_<step>_<stage>.nc`. A target says which with
`tape: <step>_<stage>` (`yearly_eq`); there is no default, since the stage is the case's choice.
A variable comes back for the one pixel the run mask enables, as (time), (time, pft),
(time, compartment, pft) or (time, layer).

THE MODEL'S OWN VERDICT is `output/run_status.nc`: 100 for a pixel that ran to the end
(`include/errorcode.h`, `STATUS_SUCCESS`), -100 for one that failed, -5 for a timeout. A case is
COMPLETED when every enabled pixel reads 100, not when the process exits 0.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..base import ModelBackend, case_output_dir, exec_mode
from .allocation import coupled_allocation_changes
from .output_parser import STAGES
from .parameter_parser import DvmdostemParameterParser, N_PFT, parameter_files, read_blocks, write_values
from .spec import DVMDOSTEM_SPEC

STATUS_SUCCESS = 100
COMPARTMENTS = {"leaf": 0, "stem": 1, "root": 2}
STATIC_ITEMS = ("config", "run-mask.nc")           # staged beside parameters/ from the base workspace
_TAPE_RE = re.compile(r"^(yearly|monthly|daily)_(%s)$" % "|".join(STAGES))


def community_type(config: Optional[Dict[str, Any]] = None) -> int:
    """The case's community type, from the site config's A2MC_DVMDOSTEM_CMT. No default."""
    v = (config or {}).get("A2MC_DVMDOSTEM_CMT") or os.environ.get("A2MC_DVMDOSTEM_CMT")
    if v in (None, ""):
        raise KeyError("A2MC_DVMDOSTEM_CMT is not set: the case's site config names the community "
                       "type (CMT) the case calibrates, e.g. 20")
    return int(v)


def split_id(canonical_id: str, names) -> tuple:
    """(name, 0-based plant-type column or None) for a canonical id, against the names a file set holds."""
    if canonical_id in names:
        return canonical_id, None
    head, sep, tail = canonical_id.rpartition("_")
    if sep and tail.isdigit() and head in names:
        n = int(tail)
        if not 1 <= n <= N_PFT:
            raise KeyError(f"'{canonical_id}': plant type {n} is outside 1..{N_PFT}")
        return head, n - 1
    raise KeyError(f"'{canonical_id}' names no parameter of the parameter files")


class DvmdostemBackend(ModelBackend):
    spec = DVMDOSTEM_SPEC

    # The fields of a target this backend reads beyond the shared ones: the file a variable comes
    # from, and the compartment and layer it selects. Screening passes a target's extra fields to
    # a backend only when the backend declares them, and without `compartment` a leaf, stem or
    # root target would be reduced as the sum over the three. `pfts` (a list of plant types to sum)
    # is read here on every reduce, not only by an ecosystem reduce as for EcoSIM.
    TARGET_FIELDS = ("tape", "compartment", "layer", "pfts")

    def knowledge_base_name(self, list_name: str) -> str:
        """The knowledge base keys a parameter by its label (`cmax`); a list row or a canonical id
        may carry a plant-type suffix (`cmax_3`), which is dropped. No label of the parameter
        files ends in an underscore and a number, so the suffix cannot be part of a label."""
        head, sep, tail = list_name.rpartition("_")
        return head if sep and tail.isdigit() and 1 <= int(tail) <= N_PFT else list_name

    def __init__(self):
        self._dims: Dict[str, List[str]] = {}       # variable -> its dimensions without (y, x), from the last extract

    # ---- parsing ----
    def parse_parameters(self, param_file: Path) -> Dict[str, Any]:
        return DvmdostemParameterParser().parse(param_file)

    def parse_outputs(self, output_cdl: Path) -> Dict[str, Any]:
        return self.spec.output_parser_class().parse(output_cdl)

    def read_list_value(self, param_file: Path, canonical_id: str, surface: str = "primary") -> float:
        if surface != "primary":
            raise ValueError(f"DVM-DOS-TEM has one parameter surface; got '{surface}'")
        parsed = self.parse_parameters(Path(param_file))
        name, col = split_id(canonical_id, parsed)
        p = parsed[name]
        if col is None:
            if p.kind != "scalar":
                raise ValueError(f"'{canonical_id}' has {len(p.values)} values; give the plant type, as {name}_<n>")
            return float(p.values[0])
        if p.kind != "pft":
            raise KeyError(f"'{canonical_id}': {name} is one value for the community, with no plant type")
        return float(p.values[col])

    # ---- the parameter folder ----
    def write_parameter_file(self, base_param_file: Path, modifications: Dict[str, Any],
                             output_path: Path, surface: str = "primary") -> None:
        if surface != "primary":
            raise NotImplementedError(f"DVM-DOS-TEM has one parameter surface; got '{surface}'")
        base, out = Path(base_param_file), Path(output_path)
        files = parameter_files(base)
        if not base.is_dir() or not files:
            raise FileNotFoundError(f"the base parameter folder {base} holds no cmt_*.txt file")
        cmt = community_type()
        parsed = DvmdostemParameterParser().parse(base, cmt=cmt)
        changes: Dict[tuple, float] = {}
        for cid, value in modifications.items():
            name, col = split_id(cid, parsed)
            p = parsed[name]
            if col is None and p.kind != "scalar":
                raise ValueError(f"'{cid}' has {len(p.values)} values; give the plant type, as {name}_<n>")
            if col is not None and p.kind != "pft":
                raise KeyError(f"'{cid}': {name} is one value for the community, with no plant type")
            changes[(name, col)] = float(value)
        # A sampled root share moves the stem share and the initial carbon with it (allocation.py).
        changes = coupled_allocation_changes(parsed, changes)
        by_file: Dict[str, Dict[tuple, float]] = {}
        for (name, col), value in changes.items():
            p = parsed[name]
            by_file.setdefault(p.file, {})[(p.name, col)] = float(value)
        out.mkdir(parents=True, exist_ok=True)
        for f in files:
            dst = out / f.name
            if f.name in by_file:
                write_values(f, cmt, by_file[f.name], dst)
            elif f.resolve() != dst.resolve():
                shutil.copyfile(f, dst)

    # ---- a case ----
    def create_case(self, case_name: str, param_file: Path, config: Dict[str, Any], **_unused) -> Path:
        """Make `A2MC_OUTPUT_DIR/<case_name>`: the perturbed `parameters/`, the base workspace's
        `config/` and `run-mask.nc`, and `submit.sh`."""
        case_dir = case_output_dir(config, case_name)
        binary = self.concept(config, "BINARY")
        run_args = config.get("A2MC_DVMDOSTEM_RUN_ARGS")
        base_params = config.get("A2MC_BASE_PARAM_FILE")
        missing = [n for n, v in (("A2MC_DVMDOSTEM_BINARY", binary), ("A2MC_DVMDOSTEM_RUN_ARGS", run_args),
                                  ("A2MC_BASE_PARAM_FILE", base_params)) if not v]
        if missing:
            raise KeyError(f"the site config does not set {missing}")
        cmt = community_type(config)
        base_dir = Path(base_params).parent
        case_dir.mkdir(parents=True, exist_ok=True)

        params_dst = case_dir / "parameters"
        if Path(param_file).resolve() != params_dst.resolve():
            params_dst.mkdir(exist_ok=True)
            for f in parameter_files(param_file):
                shutil.copyfile(f, params_dst / f.name)
        if not parameter_files(params_dst):
            raise FileNotFoundError(f"{params_dst} holds no cmt_*.txt file")
        for item in STATIC_ITEMS:
            src, dst = base_dir / item, case_dir / item
            if not src.exists():
                raise FileNotFoundError(f"the base workspace {base_dir} has no {item}; make it "
                                        f"with the model's pyddt-swd first (models/dvmdostem/BUILD.md)")
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                shutil.copyfile(src, dst)
        self._localize_config(case_dir / "config" / "config.js", case_dir)

        run_cmd = f"{run_args} --force-cmt {cmt}"
        tmpl = self.concept(config, "RUNTEMPLATE")
        submit = case_dir / "submit.sh"
        submit.write_text(self._render_template(Path(tmpl).read_text(), case_name, case_dir, binary, run_cmd, config)
                          if tmpl else self._plain_script(binary, run_cmd))
        submit.chmod(0o755)
        return case_dir

    @staticmethod
    def _localize_config(config_js: Path, case_dir: Path) -> None:
        """Point the two folders a run writes at the case, whatever the base workspace said."""
        text = config_js.read_text()
        text, n1 = re.subn(r'("caldata_tree_loc"\s*:\s*)"[^"]*"', r'\1"%s"' % (case_dir / "caldata"), text)
        text, n2 = re.subn(r'("output_dir"\s*:\s*)"[^"]*"', r'\1"output/"', text)
        text, n3 = re.subn(r'("parameter_dir"\s*:\s*)"[^"]*"', r'\1"parameters/"', text)
        if not (n1 == n2 == n3 == 1):
            raise ValueError(f"{config_js}: expected one caldata_tree_loc, output_dir and parameter_dir "
                             f"entry, found {n1}, {n2}, {n3}")
        config_js.write_text(text)

    @staticmethod
    def _run_block(binary: str, run_cmd: str) -> str:
        return (
            'cd "$WORK"\n'
            "rm -f A2MC_COMPLETED A2MC_FAILED\n"
            "touch A2MC_STARTED\n"
            f'EXE="{binary}"\n'
            '[ -x "$EXE" ] || { echo "ERROR: the dvmdostem binary is not at $EXE" >&2; touch A2MC_FAILED; exit 1; }\n'
            'echo "dvmdostem start: $(date)  binary=$EXE  cwd=$WORK"\n'
            "set +e\n"
            f'"$EXE" {run_cmd} > dvmdostem.log 2>&1\n'
            "RC=$?\n"
            "set -e\n"
            'echo "dvmdostem end:   $(date)  rc=$RC"\n'
            'if [ "$RC" -ne 0 ] || [ ! -f output/run_status.nc ]; then touch A2MC_FAILED; exit 1; fi\n'
            "touch A2MC_COMPLETED\n")

    def _plain_script(self, binary: str, run_cmd: str) -> str:
        return ("#!/bin/bash\n# A2MC DVM-DOS-TEM case run script.\nset -eu\n"
                'WORK="$(cd "$(dirname "$0")" && pwd)"\n' + self._run_block(binary, run_cmd))

    def _render_template(self, tmpl: str, case_name: str, case_dir: Path, binary: str, run_cmd: str,
                         config: Dict[str, Any]) -> str:
        subs = {
            "CASE_NAME": case_name,
            "ACCOUNT": config.get("A2MC_HPC_ACCOUNT", ""),
            "QUEUE": config.get("A2MC_HPC_QUEUE", "shared"),
            "WALLTIME": config.get("A2MC_HPC_WALLTIME", ""),
            "OUTPUT_DIR": str(case_dir),
            "MODEL_BINARY": binary,
            "RUN_CMD": run_cmd,
            "MODULES": self.concept(config, "MODULES", "# no runtime environment needed: the binary carries its library path"),
            "PRE_RUN_HOOK": self.concept(config, "PRE_RUN_HOOK", "# (none)"),
            "POST_RUN_HOOK": self.concept(config, "POST_RUN_HOOK", "# (none)"),
        }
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
    def run_pixels(self, case_path: Path) -> List[tuple]:
        """The (row, column) pixels the case's run mask enables."""
        import netCDF4 as nc
        import numpy as np
        with nc.Dataset(Path(case_path) / "run-mask.nc") as d:
            run = np.asarray(d.variables["run"][:])
        return [tuple(int(i) for i in ix) for ix in np.argwhere(run > 0)]

    def check_case_status(self, case_path: Path) -> str:
        case_path = Path(case_path)
        if (case_path / "A2MC_FAILED").exists():
            return "FAILED"
        if (case_path / "A2MC_COMPLETED").exists():
            return "COMPLETED" if self.failed_pixels(case_path) == [] else "FAILED"
        return "RUNNING" if (case_path / "A2MC_STARTED").exists() else "PENDING"

    def failed_pixels(self, case_path: Path) -> Optional[List[tuple]]:
        """Enabled pixels whose run status is not success; None when there is no status file."""
        import netCDF4 as nc
        import numpy as np
        f = Path(case_path) / "output" / "run_status.nc"
        if not f.is_file():
            return None
        with nc.Dataset(f) as d:
            status = np.ma.filled(d.variables["run_status"][:], 0)
        return [p for p in self.run_pixels(case_path) if int(status[p]) != STATUS_SUCCESS]

    # ---- output ----
    def extract_history_variables(self, case_path: Path, variables: List[str],
                                  time_range: Optional[tuple] = None, tape: str = "h0") -> Dict[str, Any]:
        """{variable: array for the case's one run pixel}, from `output/<Name>_<tape>.nc`."""
        import netCDF4 as nc
        import numpy as np
        if not _TAPE_RE.match(str(tape)):
            raise KeyError(f"tape '{tape}' is not <yearly|monthly|daily>_<{'|'.join(STAGES)}>: a DVM-DOS-TEM "
                           f"target names the file its variable is read from, e.g. tape: yearly_eq")
        case_path = Path(case_path)
        pixels = self.run_pixels(case_path)
        if len(pixels) != 1:
            raise ValueError(f"{case_path.name}: the run mask enables {len(pixels)} pixels; a calibration case is one")
        y, x = pixels[0]
        out: Dict[str, Any] = {}
        for name in variables:
            f = case_path / "output" / f"{name}_{tape}.nc"
            if not f.is_file():
                raise FileNotFoundError(f"{f} does not exist: is {name} switched on in the case's "
                                        f"config/output_spec.csv, and the stage's output in config.js?")
            with nc.Dataset(f) as d:
                v = d.variables[name]
                dims = list(v.dimensions)
                if dims[-2:] != ["y", "x"] or dims[0] != "time":
                    raise ValueError(f"{f.name}: unexpected dimensions {dims}")
                arr = np.ma.filled(np.ma.asarray(v[..., y, x], dtype=float), np.nan)
            if time_range is not None:
                arr = arr[time_range[0]:time_range[1]]
            self._dims[name] = dims[:-2]
            out[name] = arr
            out.setdefault("time", np.arange(arr.shape[0]))
        return out

    def select_group_series(self, data: Any, target: Dict[str, Any]) -> Any:
        """A (time,) series from one variable: the plant type and compartment the target names,
        summed over the ones it does not. `pfts`, a list of 1-based plant types, sums those alone;
        it and `pft` are exclusive. A by-layer variable needs the target's `layer`."""
        import numpy as np
        arr = np.asarray(data, dtype=float)
        var = target.get("variable", "<variable>")
        dims = self._dims.get(var) or {1: ["time"], 3: ["time", "pftpart", "pft"]}.get(arr.ndim)
        if dims is None or len(dims) != arr.ndim:
            raise ValueError(f"{var}: cannot tell the axes of an array of shape {arr.shape}; extract it first")
        for axis in range(arr.ndim - 1, 0, -1):
            dim = dims[axis]
            if dim == "pft":
                pft, pfts = target.get("pft"), target.get("pfts")
                if pfts is not None:
                    if pft not in (None, "", "all"):
                        raise KeyError(f"{var}: the target names both `pft` and `pfts`; give one")
                    slots = [int(n) for n in (pfts if isinstance(pfts, (list, tuple)) else [pfts])]
                    bad = [n for n in slots if not 1 <= n <= arr.shape[axis]]
                    if not slots or bad or len(set(slots)) != len(slots):
                        raise IndexError(f"{var}: pfts {pfts!r} must be distinct plant types in 1..{arr.shape[axis]}")
                    arr = np.nansum(np.take(arr, [n - 1 for n in slots], axis=axis), axis=axis)
                elif pft in (None, "", "all"):
                    arr = np.nansum(arr, axis=axis)
                else:
                    n = int(pft)
                    if not 1 <= n <= arr.shape[axis]:
                        raise IndexError(f"{var}: plant type {n} is outside 1..{arr.shape[axis]}")
                    arr = np.take(arr, n - 1, axis=axis)
            elif dim == "pftpart":
                part = target.get("compartment")
                if part in (None, "", "all"):
                    arr = np.nansum(arr, axis=axis)
                else:
                    if str(part).lower() not in COMPARTMENTS:
                        raise KeyError(f"{var}: compartment '{part}' is not one of {sorted(COMPARTMENTS)}")
                    arr = np.take(arr, COMPARTMENTS[str(part).lower()], axis=axis)
            else:
                layer = target.get("layer")
                if layer is None:
                    raise KeyError(f"{var} is written by {dim}; the target must name a `layer` (1-based)")
                arr = np.take(arr, int(layer) - 1, axis=axis)
        return arr

    def list_diagnostic_tools(self) -> List[Path]:
        return []

"""ATS ModelBackend.

Drives ATS as a standalone executable: one working directory per ensemble member, each
running ``ats <case>.xml`` (MPI) and producing HDF5/XDMF visualization + delimited-text
observation files, each named and delimited by the deck (``observation output filename``,
``delimiter``), so ``.dat`` and ``.csv`` are both common.

Implementation status (v0.1, standalone target):
    * parse_parameters / parse_outputs / write_parameter_file  — COMPLETE (XML in/out).
    * create_case / submit_ensemble / check_case_status / extract_history_variables
      — functional-minimal: they encode the real ATS run shape (stage deck, srun ats,
      completion markers, observation-file extraction) but the run-template + observation-injection
      polish is deferred (Yellow adapter conformance is correct at the RAG stage).

The framework never looks inside these methods; it only relies on their contract.
"""

from __future__ import annotations

import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..base import ModelBackend, case_output_dir, exec_mode
from .output_parser import (
    ATSOutputParser,
    is_observation_file,
    observation_column_name,
    read_observation_header,
    read_observation_meta,
    split_observation_row,
)
from .parameter_parser import ATSParameterParser, set_parameter_values
from .spec import ATS_SPEC


class ATSBackend(ModelBackend):
    """Standalone-ATS backend. Parameter/output I/O is complete; run wiring is v0.1."""

    spec = ATS_SPEC

    # ---- Parameter and output parsing ----

    def parse_parameters(self, param_file: Path) -> Dict[str, Any]:
        return ATSParameterParser().parse(Path(param_file))

    def parse_outputs(self, output_cdl: Path) -> Dict[str, Any]:
        return ATSOutputParser().parse(Path(output_cdl))

    # ---- Parameter-list rows ----

    def list_rows_for_seed_parameter(self, seed_name, seed_meta, files, groups=None):
        """One row per deck address that is an instance of the seed parameter.

        The seed holds one entry per parameter name; a deck holds that parameter once per
        region, each at its own address, and the parser's ``parameter`` field says which name an
        address is an instance of. The row's ``name`` is the address, the id the writer takes,
        and ``pft`` is empty. ``groups``, when given, keeps the rows whose region is listed.
        """
        role = (seed_meta or {}).get("role")
        if role and role != "calibratable":
            raise LookupError(f"the seed marks it '{role}', not calibratable")
        primary = files.get("primary")
        if primary is None:
            raise LookupError("no deck was supplied")
        rows = []
        for address, rec in self.parse_parameters(Path(primary)).items():
            if rec["parameter"] != seed_name:
                continue
            if groups and rec["region"] not in groups:
                continue
            rows.append({"name": address, "pft": "", "surface": "primary",
                         "region": rec["region"], "value": rec["default"],
                         "units": rec["units"], "description": seed_name})
        if not rows:
            raise LookupError(f"no address in {Path(primary).name} is an instance of it")
        return rows

    def knowledge_base_name(self, list_name):
        """An ATS row names a deck address; the knowledge base keys the parameter it is an
        instance of (``.../WRM parameters/till/van Genuchten alpha [Pa^-1]`` is one
        ``van Genuchten alpha``)."""
        from .parameter_parser import address_parameter_name
        return address_parameter_name(list_name) if "/" in list_name else list_name

    def read_list_value(self, param_file, canonical_id, surface="primary"):
        """The deck's value at an address; the id of an ATS row is the address itself."""
        if surface != "primary":
            raise ValueError(f"ATS has a single (primary) parameter surface; got surface={surface!r}.")
        parsed = self.parse_parameters(Path(param_file))
        if canonical_id not in parsed:
            raise KeyError(f"address '{canonical_id}' is not in {Path(param_file).name}")
        return float(parsed[canonical_id]["default"])

    # ---- Parameter file I/O ----

    def write_parameter_file(
        self,
        base_param_file: Path,
        modifications: Dict[str, Any],
        output_path: Path,
        surface: str = "primary",
    ) -> None:
        """Apply ``{address: value}`` modifications to a base ATS XML deck and write it.

        Addresses are the ``a/b/c/leaf`` paths emitted by ATSParameterParser. Fails loud
        (ValueError) if any address is not found in the deck.
        """
        if surface != "primary":
            raise ValueError(
                f"ATS has a single (primary) parameter surface; got surface={surface!r}."
            )
        tree = ET.parse(Path(base_param_file))
        root = tree.getroot()
        missing = set_parameter_values(root, modifications)
        if missing:
            raise ValueError(
                f"write_parameter_file: {len(missing)} address(es) not found in "
                f"{base_param_file}: {sorted(missing)[:5]}"
                + (" ..." if len(missing) > 5 else "")
            )
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        tree.write(Path(output_path), encoding="utf-8", xml_declaration=False)

    # ---- Case creation and submission ----

    def create_case(
        self,
        case_name: str,
        param_file: Path,
        config: Dict[str, Any],
        secondary_param_file: Optional[Path] = None,
    ) -> Path:
        """Create the ATS run directory ``A2MC_OUTPUT_DIR/<case_name>``: stage the deck as
        ``<case_name>.xml`` there and render a submit script that runs ``ats`` on it.

        ``param_file`` is the (already parameter-modified) ATS XML deck. ``config`` supplies
        run settings; recognized keys:
            A2MC_OUTPUT_DIR             — ensemble output root, the same key every adapter
                                          backend reads (required: see models.base.case_output_dir)
            A2MC_MODEL_BINARY / ats_exe — the ats executable: the shared concept name, which an
                                          ATS site config sets from A2MC_ATS_BINARY on the next
                                          line (models/base.py CONCEPT_ROLES; default: "ats")
            A2MC_MPI_LAUNCH / mpi_launch— e.g. "srun -n 8" or "mpirun -np 4" (default: "")
        """
        if config.get("A2MC_ATS_EXE") and not self.concept(config, "BINARY"):
            raise KeyError(
                "A2MC_ATS_EXE was renamed A2MC_ATS_BINARY, the A2MC_<MODEL>_BINARY name every "
                "adapter model uses for its executable: set A2MC_ATS_BINARY in the site config")
        case_dir = case_output_dir(config, case_name)
        case_dir.mkdir(parents=True, exist_ok=True)

        deck_dst = case_dir / f"{case_name}.xml"
        if Path(param_file).resolve() != deck_dst.resolve():
            shutil.copyfile(Path(param_file), deck_dst)

        ats_exe = self.concept(config, "BINARY") or config.get("ats_exe") or "ats"
        submit = case_dir / "submit.sh"

        # With a run template named (A2MC_MODEL_RUNTEMPLATE, from the site config's
        # A2MC_ATS_RUNTEMPLATE), render it: the Slurm header, the build's runtime environment,
        # srun, and the observation-file check. Without one, write the plain local script below.
        tmpl = self.concept(config, "RUNTEMPLATE")
        if tmpl:
            submit.write_text(self._render_template(Path(tmpl).read_text(), case_name, case_dir,
                                                    deck_dst, ats_exe, config))
            submit.chmod(0o755)
            return case_dir

        launch = config.get("A2MC_MPI_LAUNCH") or config.get("mpi_launch") or ""
        run_cmd = f"{launch} {ats_exe} {deck_dst.name}".strip()
        submit.write_text(
            "#!/bin/bash\n"
            "# A2MC ATS case run script (v0.1). Runs ATS on the staged deck.\n"
            f"cd \"$(dirname \"$0\")\"\n"
            f"{run_cmd}\n"
            "rc=$?\n"
            'if [ $rc -eq 0 ]; then touch A2MC_COMPLETED; else touch A2MC_FAILED; fi\n'
            "exit $rc\n"
        )
        submit.chmod(0o755)
        return case_dir

    def _render_template(self, tmpl: str, case_name: str, case_dir: Path, deck: Path,
                         ats_exe: str, config: Dict[str, Any]) -> str:
        """Fill a runtemplate's {{PLACEHOLDER}}s from the site config; refuse an unfilled one."""
        import re
        subs = {
            "CASE_NAME": case_name,
            "ACCOUNT": config.get("A2MC_HPC_ACCOUNT", ""),
            "QUEUE": config.get("A2MC_HPC_QUEUE", "regular"),
            "NODES": config.get("A2MC_HPC_NODES", "1"),
            "MPI_RANKS": config.get("A2MC_HPC_MPI_RANKS", "1"),
            "CPUS_PER_TASK": config.get("A2MC_HPC_CPUS_PER_TASK", "1"),
            "WALLTIME": config.get("A2MC_HPC_WALLTIME", ""),
            "OUTPUT_DIR": str(case_dir),
            "OMP_NUM_THREADS": config.get("A2MC_OMP_NUM_THREADS", "1"),
            "MODEL_BINARY": ats_exe,
            "RUN_CMD": str(deck),               # the template's DECK={{RUN_CMD}}
            "MODULES": self.concept(config, "MODULES", "# no runtime environment named"),
            "PRE_RUN_HOOK": self.concept(config, "PRE_RUN_HOOK", "# (none)"),
            "POST_RUN_HOOK": self.concept(config, "POST_RUN_HOOK", "# (none)"),
        }
        empty = sorted(k for k in ("ACCOUNT", "WALLTIME") if not str(subs[k]).strip())
        if empty:
            raise KeyError(f"the run template needs {empty} from the site config "
                           f"(A2MC_HPC_ACCOUNT, A2MC_HPC_WALLTIME)")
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

    def submit_ensemble(
        self,
        case_paths: List[Path],
        config: Dict[str, Any],
    ) -> List[str]:
        """Submit each case's ``submit.sh``, by ``A2MC_EXEC_MODE`` (``models.base.exec_mode``), the
        switch EcoSIM reads too, set in the machine config: 'hpc' submits it with sbatch and
        returns what sbatch printed; 'local' runs it on this machine in the background and
        returns ``local:<pid>``. Unset is refused, and so is 'local' on a machine with a
        scheduler, where it would run on a login node.
        """
        mode = exec_mode(config)
        job_ids: List[str] = []
        for case_dir in case_paths:
            script = Path(case_dir) / "submit.sh"
            if mode == "hpc":
                out = subprocess.run(
                    ["sbatch", str(script)],
                    capture_output=True, text=True, cwd=str(case_dir),
                )
                job_ids.append(out.stdout.strip() or f"submit-error:{case_dir}")
            else:
                proc = subprocess.Popen(["bash", str(script)], cwd=str(case_dir))
                job_ids.append(f"local:{proc.pid}")
        return job_ids

    def check_case_status(self, case_path: Path) -> str:
        case_path = Path(case_path)
        if (case_path / "A2MC_COMPLETED").exists():
            return "COMPLETED"
        if (case_path / "A2MC_FAILED").exists():
            return "FAILED"
        # A staged-but-unstarted case has a submit script but no marker.
        if (case_path / "submit.sh").exists():
            return "PENDING"
        return "PENDING"

    # ---- Output extraction ----

    def extract_history_variables(
        self,
        case_path: Path,
        variables: List[str],
        time_range: Optional[tuple] = None,
        tape: str = "h0",
    ) -> Dict[str, Any]:
        """Read requested observation series from the case's observation files.

        ``tape`` is IGNORED: ATS writes a single observation output, no multi-tape concept
        (accepted only for signature parity with the model-agnostic caller,
        ``tools/model_evaluate_case.py``).

        Returns ``{variable_name: numpy.ndarray}`` plus a ``"time"`` key when a time column
        is present. Best-effort: matches requested names against the observation files' header
        columns (unit brackets stripped). ATS must have been asked to observe these (deck
        observations block) or they will be absent.

        An observation file is recognised by the first line ATS writes into it, not by its
        suffix: the deck names the file, and a case directory can hold other ``.dat`` files
        (a geochemistry database) that are not observations. Each file's rows are split on the
        delimiter its own header row uses. Reading stops at the first row that does not parse,
        which can only be a run's torn last line; the census before scoring is what catches a
        series that ends early.
        """
        import numpy as np

        case_path = Path(case_path)
        obs_files = sorted(
            p for p in case_path.iterdir() if p.is_file() and is_observation_file(p)
        )
        result: Dict[str, Any] = {}
        for obs in obs_files:
            labels, delimiter, n_header = read_observation_header(obs)
            # Column names (units stripped) in file order, one per label.
            cols = [observation_column_name(label) for label in labels]
            rows: List[List[float]] = []
            with open(obs, "r") as fh:
                for i, line in enumerate(fh):
                    if i < n_header or not line.strip():
                        continue
                    fields = split_observation_row(line, delimiter)
                    try:
                        row = [float(f) for f in fields]
                    except ValueError:
                        break
                    if len(row) != len(labels):
                        break
                    rows.append(row)
            if not rows:
                continue
            data = np.asarray(rows)
            n = min(len(cols), data.shape[1])
            colmap = {cols[i]: data[:, i] for i in range(n)}
            # Also key each single-vector column as `<variable>@<region>`, read from the file's
            # own header blocks: the identity ATS gives an observation, so a target can name a
            # registry field and its region (`surface-water_flux` over `external_sides`) rather
            # than a column label the deck author chose. Only when every observable is one
            # column does the header map one-to-one onto the columns.
            meta = read_observation_meta(obs)
            if len(meta) == len(cols) and all(m.get("vectors", 1) == 1 for m in meta[1:]):
                for i, m in enumerate(meta[1:], start=1):
                    if m.get("variable") and m.get("region") and i < n:
                        colmap.setdefault(f"{m['variable']}@{m['region']}", data[:, i])
            # Time column heuristic.
            for tkey in ("time", "cycle", "time [s]"):
                if tkey in colmap and "time" not in result:
                    result["time"] = colmap[tkey]
            for v in variables:
                if v in colmap:
                    result[v] = colmap[v]
                # a requested registry field returns every region it is observed over
                for k, col in colmap.items():
                    if k.startswith(f"{v}@"):
                        result[k] = col
        return result

    # ---- Derived (full-series) target reductions ----

    MODEL_REDUCES = frozenset({"discharge_series"})

    #: The target fields `discharge_series` reads beyond the shared ones (variable, window,
    #: observed_series_file); screening passes these from a target's spec as written.
    TARGET_FIELDS = ("region", "metric", "obs_unit", "model_start_date", "time_integrated",
                     "area_m2", "molar_mass_kg_per_mol")

    #: kg of water per mol; a target may override it (`molar_mass_kg_per_mol`) to match a study
    WATER_MOLAR_MASS = 0.0180153
    _DEPTH_UNIT = {"m": 1.0, "cm": 100.0, "mm": 1000.0}

    def reduce_derived(self, extracted: Dict[str, Any], target: Dict[str, Any], how: str) -> float:
        """``discharge_series``: a whole daily discharge series, scored by a skill metric.

        Returns ``1 + cost`` with ``cost = 1 - <metric>`` (KGE by default), for a target that
        declares the SENTINEL ``observed: 1.0``: the shared relative-error aggregation then
        recovers the cost exactly, ``|(1 + cost) - 1| / 1 == cost``, the convention PFLOTRAN's
        ``outflow_flux`` set. ``discharge_series_metrics`` returns every reported metric.
        """
        if how == "discharge_series":
            return 1.0 + self.discharge_series_metrics(extracted, target)["cost"]
        return super().reduce_derived(extracted, target, how)

    def discharge_series(self, extracted: Dict[str, Any], target: Dict[str, Any]) -> Dict[str, Any]:
        """A simulated daily discharge aligned to a measured one, in the measured unit.

        Returns `days` (the measured days in the window, all covered by the run), `simulated` and
        `observed` (arrays on those days), and `simulated_all` (every simulated day, date to depth),
        so a figure draws exactly the series `discharge_series_metrics` scores.

        The target declares everything the alignment depends on; a missing field is refused,
        never defaulted, because a guessed calendar scores a plausible number on the wrong days:

            variable, region         the observation as ATS identifies it (`surface-water_flux`
                                     over `external_sides`); without `region`, `variable` must be
                                     a column label
            observed_series_file     CSV, first two columns `date,value` (ISO date, depth/day)
            model_start_date         the calendar date at model time 0 (ISO)
            time_integrated          true when the observation is time-integrated: the row at
                                     time t days then covers the day from t-1 to t, dated
                                     start + t - 1 (amanzi UnstructuredObservations.cc:128-158)
            area_m2                  catchment area the flux is spread over
            obs_unit                 m, cm or mm of water per day
            window                   [first, last] ISO dates, inclusive
            molar_mass_kg_per_mol    optional, default 0.0180153

        Refused, not scored: a simulated series that is not daily, and any measured day in the
        window the simulation does not cover (a truncated run is not a smaller sample).
        """
        import csv
        import datetime as _dt
        import numpy as np

        name = target.get("name", target.get("variable"))
        need = ("variable", "observed_series_file", "model_start_date", "time_integrated",
                "area_m2", "obs_unit", "window")
        missing = [k for k in need if k not in target]
        if missing:
            raise ValueError(f"target {name!r}: reduce 'discharge_series' needs {missing}")
        key = (f"{target['variable']}@{target['region']}" if target.get("region")
               else target["variable"])
        if key not in extracted or "time" not in extracted:
            raise KeyError(f"target {name!r}: {key!r} or 'time' not in the extracted series "
                           f"{sorted(extracted)}")
        unit = target["obs_unit"]
        if unit not in self._DEPTH_UNIT:
            raise ValueError(f"target {name!r}: obs_unit {unit!r} is not one of "
                             f"{sorted(self._DEPTH_UNIT)}")

        t = np.asarray(extracted["time"], dtype=float)
        q = np.asarray(extracted[key], dtype=float)
        if bool(target["time_integrated"]):
            t, q = t[t >= 1.0], q[t >= 1.0]       # row 0 is the initial state, not a day
            offset = -1
        else:
            offset = 0
        steps = np.diff(t)
        if steps.size and not np.allclose(steps, 1.0, atol=1e-6):
            raise ValueError(f"target {name!r}: the simulated series is not daily (steps "
                             f"{sorted(set(np.round(steps, 6)))[:5]} days); refusing to align it")
        start = _dt.date.fromisoformat(str(target["model_start_date"]))
        molar = float(target.get("molar_mass_kg_per_mol", self.WATER_MOLAR_MASS))
        factor = molar / 1000.0 / float(target["area_m2"]) * self._DEPTH_UNIT[unit]
        sim = {start + _dt.timedelta(days=int(round(ti)) + offset): qi * factor
               for ti, qi in zip(t, q)}

        series_path = Path(target["observed_series_file"])
        if not series_path.is_absolute():
            series_path = Path(__file__).resolve().parents[2] / series_path
        obs = {}
        with open(series_path, newline="") as fh:
            for row in csv.reader(fh):
                try:
                    obs[_dt.date.fromisoformat(row[0].strip())] = float(row[1])
                except (ValueError, IndexError):
                    continue                       # a header or a blank value
        lo, hi = (_dt.date.fromisoformat(str(d)) for d in target["window"])
        days = sorted(d for d in obs if lo <= d <= hi and np.isfinite(obs[d]))
        if not days:
            raise ValueError(f"target {name!r}: no measured day in {lo}..{hi} in {series_path.name}")
        uncovered = [d for d in days if d not in sim]
        if uncovered:
            raise ValueError(f"target {name!r}: the simulation does not cover {len(uncovered)} "
                             f"measured day(s) in the window, first {uncovered[0]}; a truncated "
                             f"or misaligned run is refused, not scored")
        return {"days": days, "simulated": np.array([sim[d] for d in days]),
                "observed": np.array([obs[d] for d in days]), "simulated_all": sim}

    def discharge_series_metrics(self, extracted: Dict[str, Any], target: Dict[str, Any]) -> Dict[str, Any]:
        """NSE, KGE and the rescaled KGE of `discharge_series`, and the cost of the target's metric.

        `metric` on the target (kge by default, or nse or kge_rescaled) is the one the cost uses.
        """
        from tools.cost_functions import CostFunction, to_cost

        name = target.get("name", target.get("variable"))
        al = self.discharge_series(extracted, target)
        out = {m: CostFunction(m).compute(al["simulated"], al["observed"]).value
               for m in ("nse", "kge", "kge_rescaled")}
        metric = target.get("metric", "kge")
        if metric not in out:
            raise ValueError(f"target {name!r}: metric {metric!r} is not one of {sorted(out)}")
        days = al["days"]
        out.update(n=len(days), first=str(days[0]), last=str(days[-1]), metric=metric,
                   cost=to_cost(out[metric], metric))
        return out

    # ---- Diagnostic tooling ----

    def list_diagnostic_tools(self) -> List[Path]:
        tools_dir = Path(__file__).parent / "tools"
        if not tools_dir.exists():
            return []
        return sorted(tools_dir.glob("test_*.py"))

"""Output registry parser for DVM-DOS-TEM.

DVM-DOS-TEM has no single history tape. Which variables a run writes is a table,
`config/output_spec.csv`, one row per variable, and a run writes ONE NetCDF file per variable:
`<Name>_<yearly|monthly|daily>_<stage>.nc` in its `output/` folder (stage: `pr`, `eq`, `sp`,
`tr`, `sc`). The table is therefore the model's output registry, and it is read here.

A row's six resolution columns say what the variable can be written at, and whether it is:

    Yearly, Monthly, Daily        the time steps
    PFT, Compartments, Layers     by plant type, by plant compartment (leaf, stem, root), by soil layer

In each column a cell is one of: `invalid` (the variable cannot be written at that resolution),
empty (it can, and is switched off), `forced` (always written so), or any other text (switched
on). A variable with no time step switched on is not written at all.

`parse(path)` takes either the CSV itself or the committed registry JSON that
`scripts/extract_dvmdostem_outputs.py` makes from it, and returns `{Name: DvmdostemOutputVariable}`.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

TIME_STEPS = ("Yearly", "Monthly", "Daily")
AXES = ("PFT", "Compartments", "Layers")
STAGES = ("pr", "eq", "sp", "tr", "sc")

# variable name -> category, by what the variable is (assigned from its description and units)
_CATEGORY_WORDS = (
    ("forcing", ("DRIVING",)),
    ("fire", ("BURN", "FIRE", "DEADC", "DEADN", "DWDC", "DWDN", "ROLB", "MOSSDEATH")),
    ("nitrogen", ("AVLN", "ORGN", "VEGN", "NUPTAKE", "INNUPTAKE", "NETNMIN", "NIMMOB", "NRESORB", "NRESORPTION",
                  "LTRFALN", "NDRAIN", "NINPUT", "NLOST", "NREQ", "LFNVN", "LFVN")),
    ("carbon_flux", ("GPP", "NPP", "RG", "RM", "RH", "RECO", "NEE", "LTRFAL", "INGPP", "INNPP")),
    ("carbon_pool", ("VEGC", "SHLWC", "DEEPC", "MINEC", "SOMA", "SOMCR", "SOMPR", "SOMRAWC", "AVLC", "LFNVC", "LFVC", "SOC")),
    ("water", ("EET", "PET", "TRANS", "EVAP", "RUNOFF", "DRAIN", "QINFIL", "QDRAIN", "QRUNOFF", "VWC", "LWC", "IWC",
               "RAIN", "SNOW", "SWE", "WATERTAB", "PERC")),
    ("thermal", ("TLAYER", "TSHLW", "TDEEP", "TMINE", "TSOIL", "ALD", "TCLAYER", "HK", "FRONT", "TCDEEP", "TCSHLW",
                 "TCMIN", "PERMAFROST")),
    ("structure", ("LAI", "THICK", "LAYER", "DEPTH", "ROOT", "POROS", "BD", "CMTNUM", "YSD", "LAT", "DEEPDZ", "MOSSDZ",
                   "SHLWDZ", "GROWEND", "GROWSTART")),
)


def _state(cell: Optional[str]) -> str:
    c = (cell or "").strip()
    return "invalid" if c == "invalid" else ("available" if c == "" else ("forced" if c == "forced" else "on"))


@dataclass
class DvmdostemOutputVariable:
    name: str
    description: str = ""
    units: str = ""
    data_type: str = ""
    states: Dict[str, str] = field(default_factory=dict)    # column -> invalid | available | on | forced

    def can(self, column: str) -> bool:
        return self.states.get(column, "invalid") != "invalid"

    @property
    def time_steps(self) -> List[str]:
        return [t.lower() for t in TIME_STEPS if self.can(t)]

    @property
    def axes(self) -> List[str]:
        return [a for a in AXES if self.can(a)]

    @property
    def dimensions(self) -> List[str]:
        d = ["time"]
        d += ["pftpart"] if self.can("Compartments") else []
        d += ["pft"] if self.can("PFT") else []
        d += ["layer"] if self.can("Layers") else []
        return d + ["y", "x"]

    @property
    def dimension_level(self) -> str:
        if self.can("PFT") and self.can("Compartments"):
            return "pft_compartment"
        if self.can("PFT"):
            return "pft"
        return "layer" if self.can("Layers") else "site"

    @property
    def is_pft_specific(self) -> bool:
        return self.can("PFT")

    @property
    def long_name(self) -> str:
        res = ", ".join(self.time_steps) or "no time step"
        by = " by " + ", ".join(a.lower() for a in self.axes) if self.axes else ""
        return f"{self.description} [{self.units or 'no units stated'}]; written {res}{by}"

    @property
    def category(self) -> str:
        up = self.name.upper()
        for cat, words in _CATEGORY_WORDS:
            if any(up.startswith(w) or up == w for w in words):
                return cat
        return ""

    def file_name(self, time_step: str, stage: str) -> str:
        """The file a run writes this variable to, for a time step and a run stage."""
        if time_step.capitalize() not in TIME_STEPS or not self.can(time_step.capitalize()):
            raise ValueError(f"{self.name} cannot be written {time_step}; it can be: {self.time_steps}")
        if stage not in STAGES:
            raise ValueError(f"unknown run stage {stage!r}; one of {STAGES}")
        return f"{self.name}_{time_step.lower()}_{stage}.nc"

    def to_dict(self) -> dict:
        return {"name": self.name, "description": self.description, "units": self.units,
                "data_type": self.data_type, "states": dict(self.states), "time_steps": self.time_steps,
                "axes": self.axes, "dimensions": self.dimensions, "dimension_level": self.dimension_level,
                "category": self.category, "long_name": self.long_name}


def read_output_spec(path) -> Dict[str, DvmdostemOutputVariable]:
    out: Dict[str, DvmdostemOutputVariable] = {}
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            name = (row.get("Name") or "").strip()
            if not name:
                continue
            out[name] = DvmdostemOutputVariable(
                name=name, description=(row.get("Description") or "").strip(),
                units=(row.get("Units") or "").strip(), data_type=(row.get("Data Type") or "").strip(),
                states={c: _state(row.get(c)) for c in TIME_STEPS + AXES})
    return out


class DvmdostemOutputParser:
    """`parse(path)` -> {Name: DvmdostemOutputVariable}, from output_spec.csv or the registry JSON."""

    def __init__(self):
        self._vars: Optional[Dict[str, DvmdostemOutputVariable]] = None

    def parse(self, file_path) -> Dict[str, DvmdostemOutputVariable]:
        p = Path(file_path)
        if p.suffix.lower() == ".json":
            doc = json.loads(p.read_text())
            self._vars = {v["name"]: DvmdostemOutputVariable(
                name=v["name"], description=v.get("description", ""), units=v.get("units", ""),
                data_type=v.get("data_type", ""), states=dict(v.get("states", {}))) for v in doc["variables"]}
        else:
            self._vars = read_output_spec(p)
        if not self._vars:
            raise ValueError(f"no output variable found in {p}")
        return self._vars

    def get_pft_variables(self) -> List[DvmdostemOutputVariable]:
        return [v for v in (self._vars or {}).values() if v.is_pft_specific]

"""Output registry parser and output-file reader for ecosys.

ecosys has no history tape. A run writes whitespace-padded text files, one header row and one row
per day (or hour), into its `outputs/` folder. Which files and columns, from the model's writers
at commit 8e15619, is recorded in the output registry
`docs/ecosys-knowledge-base/ecosys_output_info_8e15619.yaml` (made from the source and checked
against a real run's headers):

  * Ten output-control entries per scene in the runscript: entries 1-5 hourly carbon, water,
    nitrogen, phosphorus, heat; 6-10 daily. An entry names a control file (`dc`) or `NO`.
  * A control file's lines 3..102 switch slots 1..100 on (YES) or off: slots 1-50 the soil
    columns of that tape, 51-100 its plant columns. Columns appear in slot order.
  * Per-cell files are named `<XX><YY><Z><YYYY><tape>.txt`: column and row (a 0 then one digit),
    Z = 0 for soil or the plant slot 1..5 in that cell, the scene's start year, and the control
    file's name. A plant file has a row only on days its plant type is present.
  * Every column has a temporal meaning (a stock, a daily sum, a running total since 1 January,
    ...) and an area basis: `cell` (per m2 of the cell) or `landscape` (divided by the summed area
    of ALL cells, so on a multi-cell grid a cell's value is a fraction of its per-cell value).

`EcosysOutputParser().parse(registry)` returns `{column: EcosysOutputColumn}`, one record per column
header, which is what A2MC's shared validators look a target's or a seed's output name up in. A
header can be written on several tapes (a daily stock and its hourly rate, a soil and a plant
quantity under one name); the record's `tapes` lists all of them and its other fields describe
the first. `parse_by_tape(registry)` returns `{"<tape>:<column>": EcosysOutputColumn}`, one record
per tape, for a reader that needs each tape's own units and meaning.
`read_output_file(path)` reads one output file into its header and rows.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REGISTRY = Path(__file__).resolve().parents[2] / "docs" / "ecosys-knowledge-base" / "ecosys_output_info_8e15619.yaml"
ENTRY_TAPE = {1: "hourly_carbon", 2: "hourly_water", 3: "hourly_nitrogen", 4: "hourly_phosphorus", 5: "hourly_heat",
              6: "daily_carbon", 7: "daily_water", 8: "daily_nitrogen", 9: "daily_phosphorus", 10: "daily_heat"}
# Fortran's E16.8 drops the letter E when the exponent needs three digits: 0.12345678-100
_NO_E = re.compile(r"^([+-]?\d*\.\d+)([+-]\d{3})$")
TEXT_COLUMNS = ("DATE", "GROWTH_STG")


@dataclass
class EcosysOutputColumn:
    name: str
    tape: str                      # e.g. plant_daily_carbon
    kind: str                      # soil or plant
    resolution: str                # daily or hourly
    slot: int
    units: Optional[str] = None
    semantics: str = "UNKNOWN"
    area_basis: str = "cell"
    meaning: str = ""
    variable: str = ""
    written_at: str = ""
    control_entry: int = 0
    tapes: List[str] = field(default_factory=list)   # every tape that writes this header

    @property
    def qualified(self) -> str:
        return f"{self.tape}:{self.name}"

    @property
    def is_pft_specific(self) -> bool:
        """Whether a target on this header needs a plant slot: True when any tape writing it is a plant
        tape (one file per plant slot), False when only soil tapes (one file per cell) write it."""
        return any(t.startswith("plant_") for t in (self.tapes or [self.tape]))


@lru_cache(maxsize=4)
def registry(path: Optional[str] = None) -> Dict[str, Any]:
    import yaml
    with open(path or REGISTRY) as f:
        return yaml.safe_load(f)


class EcosysOutputParser:
    """Reads the output registry (no-arg constructor, `parse(path)`)."""

    def parse(self, registry_file: Path = REGISTRY) -> Dict[str, EcosysOutputColumn]:
        """One record per column header; `tapes` names every tape that writes it."""
        out: Dict[str, EcosysOutputColumn] = {}
        for col in self.parse_by_tape(registry_file).values():
            if col.name in out:
                out[col.name].tapes.append(col.tape)
            else:
                out[col.name] = EcosysOutputColumn(**{**col.__dict__, "tapes": [col.tape]})
        return out

    def parse_by_tape(self, registry_file: Path = REGISTRY) -> Dict[str, EcosysOutputColumn]:
        """One record per tape and header, keyed `<tape>:<column>`."""
        reg = registry(str(registry_file))
        out: Dict[str, EcosysOutputColumn] = {}
        for tape, t in reg["tapes"].items():
            for c in t["columns"]:
                col = EcosysOutputColumn(
                    name=c["name"], tape=tape, kind=t["kind"], resolution=t["resolution"], slot=int(c["slot"]),
                    units=c.get("units"), semantics=c.get("semantics", "UNKNOWN"), area_basis=c.get("area_basis", "cell"),
                    meaning=c.get("meaning", ""), variable=c.get("variable", ""), written_at=c.get("written_at", ""),
                    control_entry=int(t["runscript_output_control_entry"]), tapes=[tape])
                out[col.qualified] = col
        return out


def tape_name(kind: str, entry: int) -> str:
    """The registry's tape for a soil or plant file of output-control entry 1..10."""
    if kind not in ("soil", "plant") or entry not in ENTRY_TAPE:
        raise KeyError(f"no tape for kind '{kind}' and output-control entry {entry}")
    return f"{kind}_{ENTRY_TAPE[entry]}"


def output_file_name(column: int, row: int, plant_slot: int, year: int, control_file: str) -> str:
    """`<XX><YY><Z><YYYY><tape>.txt` (fouts.f:41-56, foutp.f:42-59); plant_slot 0 is the soil file.
    The model writes the column and the row as a 0 and one digit, so only cells 1 to 9 are named."""
    if not (1 <= column <= 9 and 1 <= row <= 9):
        raise ValueError(f"cell ({column}, {row}): the model names a column and a row with one digit, 1 to 9")
    if not 0 <= plant_slot <= 5:
        raise ValueError(f"plant slot {plant_slot} is outside 0 (soil) to 5")
    return f"0{column}0{row}{plant_slot}{year:04d}{control_file[:7]}.txt"


def _value(tok: str) -> float:
    m = _NO_E.match(tok)
    return float(f"{m.group(1)}E{m.group(2)}" if m else tok)


def read_output_file(path: Path) -> Tuple[List[str], List[Dict[str, Any]]]:
    """The header names and the rows of one per-cell output file, each row a dict keyed by header.
    DATE and GROWTH_STG stay text; trailing values with no header (the plant heat tape's two
    padding zeros) are dropped; a three-digit exponent written without E is read."""
    lines = Path(path).read_text().splitlines()
    if not lines:
        return [], []
    header = lines[0].split()
    rows: List[Dict[str, Any]] = []
    for ln in lines[1:]:
        toks = ln.split()
        if not toks:
            continue
        rows.append({name: (tok if name in TEXT_COLUMNS else _value(tok)) for name, tok in zip(header, toks)})
    return header, rows

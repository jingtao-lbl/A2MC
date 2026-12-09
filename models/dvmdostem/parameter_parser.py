"""Parser and in-place writer for DVM-DOS-TEM's parameter files (`parameters/cmt_*.txt`).

THE FORMAT, read from the files and from the model's reader (`src/CohortLookup.cpp`,
`src/TEMUtilityFunctions.cpp::parse_parameter_file`):

  * A file holds one BLOCK per community type (CMT). A block starts at a comment line
    `// CMT20 // EML Shrub Tundra // ...`.
  * Comment lines (`//...`) may follow; the last one before the data names the block's ten
    plant types (`//Betnan  Carex  Ericoid ...  // names: comments`).
  * Then DATA lines, a fixed number in a fixed order: `v0 v1 ... v9  // name: comment` gives one
    value per plant type (PFT0 to PFT9), `v  // name: comment` one value for the community.
    A few lines carry another count of values.
  * THE MODEL READS A BLOCK BY POSITION. The `// name:` text is a label for people and tools.
    So a value is changed IN PLACE: the same line, the same column, every other character of the
    file left as it was.

A parameter's NAME is the label up to its first colon, as written (`cmax`, `cfall(0)`,
`kdcrawc`). Within one file and block a name is unique; the same name can occur in two files, so
a record also carries its file, and `qualified` is `<file stem>:<name>` for the cases that need it.

`parse(path, cmt=None)` takes a parameter DIRECTORY (all `cmt_*.txt` in it) or one file, and
returns `{name: DvmdostemParameter}` for one community type: `cmt`, else the environment's
`A2MC_DVMDOSTEM_CMT`, else the first block of the first file. A name found in two files is keyed
by its qualified form in both, and listed in `parser.ambiguous`.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

N_PFT = 10
_CMT_RE = re.compile(r"^\s*//\s*CMT(\d+)\b\s*(?://\s*(.*?))?\s*(?://.*)?$")
_NUM_RE = re.compile(r"^[+-]?(?:\d+\.?\d*(?:[eEdD][+-]?\d+)?|\.\d+(?:[eEdD][+-]?\d+)?)$")

# which file holds what, for the knowledge base's categories
FILE_CATEGORY = {
    "cmt_calparbgc": "calibration_bgc",
    "cmt_bgcvegetation": "vegetation_bgc",
    "cmt_bgcsoil": "soil_bgc",
    "cmt_dimvegetation": "vegetation_structure",
    "cmt_dimground": "ground_structure",
    "cmt_envcanopy": "canopy_environment",
    "cmt_envground": "ground_environment",
    "cmt_firepar": "fire",
}
CALIBRATABLE_CATEGORIES = ("calibration_bgc", "vegetation_bgc", "soil_bgc", "canopy_environment",
                           "ground_environment", "vegetation_structure", "ground_structure")


def is_number(tok: str) -> bool:
    return bool(_NUM_RE.match(tok))


def split_data_line(line: str) -> Optional[Tuple[List[str], str, str]]:
    """(value tokens, name, comment) for a data line, or None for a comment or blank line."""
    body, sep, tail = line.partition("//")
    toks = body.split()
    if not toks or not all(is_number(t) for t in toks):
        return None
    label = tail.strip()
    name, _, comment = label.partition(":")
    return toks, name.strip(), comment.strip()


@dataclass
class DvmdostemParameter:
    name: str
    file: str                       # the file's name, e.g. cmt_calparbgc.txt
    cmt: int
    values: List[float] = field(default_factory=list)
    tokens: List[str] = field(default_factory=list)      # the values as written
    comment: str = ""
    line_index: int = -1            # 0-based line in the file
    position: int = -1              # 0-based data line within the block: what the model reads by
    pft_names: List[str] = field(default_factory=list)
    cmt_name: str = ""

    @property
    def qualified(self) -> str:
        return f"{Path(self.file).stem}:{self.name}"

    @property
    def kind(self) -> str:
        n = len(self.values)
        return "pft" if n == N_PFT else ("scalar" if n == 1 else "vector")

    @property
    def is_pft_specific(self) -> bool:
        return self.kind == "pft"

    @property
    def is_scalar(self) -> bool:
        return self.kind == "scalar"

    @property
    def is_string(self) -> bool:
        return False

    @property
    def dimensions(self) -> List[str]:
        return ["pft"] if self.kind == "pft" else ([] if self.kind == "scalar" else [f"n{len(self.values)}"])

    @property
    def default_values(self) -> Any:
        return self.values[0] if self.kind == "scalar" else list(self.values)

    @property
    def default(self) -> Any:
        return self.default_values

    @property
    def category(self) -> str:
        return FILE_CATEGORY.get(Path(self.file).stem, "")

    @property
    def category_key(self) -> str:
        return self.category

    @property
    def is_calibratable(self) -> bool:
        return self.category in CALIBRATABLE_CATEGORIES

    @property
    def units(self) -> str:
        return "unknown"            # the files state no units; the wiki and the seed do, from source

    @property
    def long_name(self) -> str:
        where = f"{self.file}, data line {self.position + 1} of the block"
        return f"{self.comment} ({where})" if self.comment else where

    @property
    def source_file(self) -> str:
        return self.file

    def __repr__(self) -> str:      # pragma: no cover
        return f"<DvmdostemParameter {self.qualified} cmt={self.cmt} {self.kind}>"


def read_blocks(path: Path) -> Dict[int, Dict[str, Any]]:
    """{cmt number: {"cmt", "name", "pft_names", "start", "params": [records in file order]}}."""
    lines = Path(path).read_text(errors="replace").split("\n")
    blocks: Dict[int, Dict[str, Any]] = {}
    cur = None
    last_comment = ""
    for i, line in enumerate(lines):
        m = _CMT_RE.match(line)
        if m:
            cur = {"cmt": int(m.group(1)), "name": (m.group(2) or "").strip(), "pft_names": [],
                   "start": i, "params": []}
            blocks[cur["cmt"]] = cur
            last_comment = ""
            continue
        if cur is None:
            continue
        data = split_data_line(line)
        if data is None:
            if line.strip().startswith("//"):
                last_comment = line
            continue
        if not cur["params"] and last_comment:
            names = last_comment.strip()[2:].split("//")[0].split()
            cur["pft_names"] = names if len(names) == N_PFT else []
        toks, name, comment = data
        cur["params"].append(DvmdostemParameter(
            name=name, file=Path(path).name, cmt=cur["cmt"],
            values=[float(t.replace("d", "e").replace("D", "e")) for t in toks], tokens=toks,
            comment=comment, line_index=i, position=len(cur["params"]), cmt_name=cur["name"]))
    for b in blocks.values():
        for p in b["params"]:
            p.pft_names = list(b["pft_names"])
    return blocks


def parameter_files(path) -> List[Path]:
    p = Path(path)
    return sorted(p.glob("cmt_*.txt")) if p.is_dir() else [p]


class DvmdostemParameterParser:
    """`parse(path, cmt=None)` -> {name: DvmdostemParameter} for one community type."""

    def __init__(self):
        self._params: Optional[Dict[str, DvmdostemParameter]] = None
        self.cmt: Optional[int] = None
        self.ambiguous: List[str] = []
        self.pft_names: List[str] = []

    def parse(self, file_path, cmt: Optional[int] = None) -> Dict[str, DvmdostemParameter]:
        files = parameter_files(file_path)
        if not files:
            raise FileNotFoundError(f"no cmt_*.txt parameter file at {file_path}")
        if cmt is None and os.environ.get("A2MC_DVMDOSTEM_CMT"):
            cmt = int(os.environ["A2MC_DVMDOSTEM_CMT"])
        found: List[DvmdostemParameter] = []
        self.pft_names = []
        for f in files:
            blocks = read_blocks(f)
            if not blocks:
                continue
            if cmt is None:
                cmt = sorted(blocks)[0]
            if cmt not in blocks:
                raise KeyError(f"{f.name} has no block for community type {cmt}; it has {sorted(blocks)}")
            found += blocks[cmt]["params"]
            self.pft_names = self.pft_names or list(blocks[cmt]["pft_names"])
        names = [p.name for p in found]
        self.ambiguous = sorted({n for n in names if names.count(n) > 1})
        self._params = {(p.qualified if p.name in self.ambiguous else p.name): p for p in found}
        self.cmt = cmt
        return self._params

    def surface_names(self, file_path) -> List[str]:
        """Every label of every community type's block, over all files at `file_path`.

        `parse` returns one community type. A label can be spelled differently in another
        community type's block (the files are written by hand), and the knowledge base describes
        each spelling a user can meet, so a check of names against the files needs them all.
        """
        return sorted({p.name for f in parameter_files(file_path)
                       for b in read_blocks(f).values() for p in b["params"] if p.name})

    def calibration_parameters(self, file_path, cmt: Optional[int] = None) -> Dict[str, DvmdostemParameter]:
        return {k: v for k, v in self.parse(file_path, cmt).items() if v.is_calibratable}

    def get_pft_count(self) -> int:
        return N_PFT

    def get_dimensions(self) -> Dict[str, int]:
        return {"pft": N_PFT}


def format_like(old_token: str, value: float) -> str:
    """A value written to 8 significant digits, in exponent form where the file used one or the
    value is very small or large."""
    if value == 0:
        return "0.0"
    if "e" in old_token.lower() or abs(value) < 1e-4 or abs(value) >= 1e7:
        return f"{value:.7e}"
    s = f"{value:.8g}"
    return s if ("." in s or "e" in s) else s + ".0"


def write_values(path, cmt: int, changes: Dict[Tuple[str, Optional[int]], float], out) -> List[str]:
    """Write a copy of one parameter file with values changed in place; returns what was changed.

    `changes` maps (name, plant-type column or None for a single value) to the new value. Only
    that value's token is replaced; the line keeps its other values, its order and its comment,
    and no line is added or removed, because the model reads the block by position.
    """
    path, out = Path(path), Path(out)
    lines = path.read_text(errors="replace").split("\n")
    blocks = read_blocks(path)
    if cmt not in blocks:
        raise KeyError(f"{path.name} has no block for community type {cmt}")
    by_name = {p.name: p for p in blocks[cmt]["params"]}
    done = []
    for (name, col), value in changes.items():
        if name not in by_name:
            raise KeyError(f"{path.name}, community type {cmt}: no parameter named {name!r}")
        p = by_name[name]
        if col is None and p.kind != "scalar":
            raise ValueError(f"{name} has {len(p.values)} values; give the plant-type column")
        idx = 0 if col is None else int(col)
        if not 0 <= idx < len(p.values):
            raise IndexError(f"{name}: column {idx} is outside its {len(p.values)} value(s)")
        line = lines[p.line_index]
        body, sep, tail = line.partition("//")
        spans = [(m.start(), m.end()) for m in re.finditer(r"\S+", body)]
        a, b = spans[idx]
        new = format_like(body[a:b], float(value))
        width = (spans[idx + 1][0] - a) if idx + 1 < len(spans) else (len(body) - a)
        cell = new.ljust(width) if len(new) < width else new + " "
        lines[p.line_index] = body[:a] + cell + body[a + width:] + sep + tail
        done.append(f"{name}[{'-' if col is None else idx}] {body[a:b]} -> {new}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines))
    return done

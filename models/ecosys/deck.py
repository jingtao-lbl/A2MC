"""An ecosys deck: the runscript, its scenes, and which file each grid cell and plant slot reads.

A DECK is a directory holding a runscript and every file it names; `ecosys.x` runs in it with the
runscript on standard input. From `f77src/ecosys_driver/main.f` at commit 8e15619, documented in
`docs/ecosys-knowledge-base/ecosys-codebase-wiki-8e15619/02_inputs_and_initialization/runscript_and_file_roles.md`:

    line 1   NHW NVN NHE NVS idispq     the grid: west and east column, north and south row
    line 2   the site file
    line 3   the topography file
    then blocks:  NAX NDX               scenarios in the block, times the block repeats
                  per scenario: NAY NDY  scenes in it, times it repeats
                  per scene, 14 lines: weather, weather options, soil management, plant
                  management, ten output-control names (1-5 hourly, 6-10 daily)
    0 0      ends the run

A scene's year is its options file's first date (`DDMMYYYY` on line 1). A plant-management file
assigns plant slots to rectangles of cells: `NH1 NV1 NH2 NV2 NS`, then NS pairs of plant-type file
and planting file (`routq.f:58-70`); the model opens a plant-type file as its first four
characters plus the site's two-digit climate zone (`routq.f:74-77`).

Author: Jing Tao with Claude
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCENE_LINES = 14


@dataclass
class Scene:
    weather: str
    options: str
    soil_management: str
    plant_management: str
    outputs: List[str] = field(default_factory=list)     # ten control-file names or NO
    year: Optional[int] = None


@dataclass
class Runscript:
    grid: Tuple[int, int, int, int]                       # NHW, NVN, NHE, NVS
    idispq: int
    site: str
    topography: str
    scenes: List[Scene] = field(default_factory=list)    # in run order, repeats expanded

    @property
    def cells(self) -> List[Tuple[int, int]]:
        nhw, nvn, nhe, nvs = self.grid
        return [(c, r) for r in range(nvn, nvs + 1) for c in range(nhw, nhe + 1)]


def _lines(path: Path) -> List[str]:
    return [ln.strip() for ln in Path(path).read_text().replace("\r", "").split("\n")]


def scene_year(deck: Path, options_file: str) -> Optional[int]:
    """The year of a scene's first date, from its options file (0000 continues the previous scene)."""
    p = Path(deck) / options_file
    if not p.is_file():
        return None
    first = _lines(p)[0].split()[0] if _lines(p) else ""
    return int(first[-4:]) if first[-4:].isdigit() else None


def parse_runscript(deck: Path, name: str) -> Runscript:
    deck = Path(deck)
    lines = [ln for ln in _lines(deck / name)]
    head = lines[0].replace(",", " ").split()
    rs = Runscript(grid=tuple(int(x) for x in head[:4]), idispq=int(head[4]) if len(head) > 4 else 0,
                   site=lines[1].split()[0], topography=lines[2].split()[0])
    i = 3
    while i < len(lines):
        nax, ndx = (int(x) for x in lines[i].replace(",", " ").split()[:2])
        i += 1
        if nax == 0 and ndx == 0:
            return rs
        block: List[Tuple[List[Scene], int]] = []
        for _ in range(nax):
            nay, ndy = (int(x) for x in lines[i].replace(",", " ").split()[:2])
            i += 1
            scenes = []
            for _ in range(nay):
                f = [lines[i + k].split()[0] if lines[i + k].split() else "" for k in range(SCENE_LINES)]
                i += SCENE_LINES
                scenes.append(Scene(weather=f[0], options=f[1], soil_management=f[2], plant_management=f[3],
                                    outputs=f[4:14], year=scene_year(deck, f[1])))
            block.append((scenes, ndy))
        for _ in range(ndx):
            for scenes, ndy in block:
                for _ in range(ndy):
                    rs.scenes.extend(scenes)
    raise ValueError(f"{deck / name}: no closing '0 0' line")


def plant_slots(deck: Path, plant_management: str) -> Dict[Tuple[int, int], List[str]]:
    """{(column, row): [plant-type file of slot 1, slot 2, ...]} from a plant-management file;
    a later block overwrites an earlier one for the cells it covers, as the reader does."""
    out: Dict[Tuple[int, int], List[str]] = {}
    if plant_management.upper() == "NO":
        return out
    lines = [ln for ln in _lines(Path(deck) / plant_management) if ln]
    i = 0
    while i < len(lines):
        nh1, nv1, nh2, nv2, ns = (int(x) for x in lines[i].replace(",", " ").split()[:5])
        names = lines[i + 1].replace(",", " ").split() if ns > 0 else []
        i += 2 if ns > 0 else 1
        files = names[0::2][:ns]
        for r in range(nv1, nv2 + 1):
            for c in range(nh1, nh2 + 1):
                out[(c, r)] = files
    return out


def plant_type_file(deck: Path, rs: Runscript, slot: int, scene: int = 0) -> str:
    """The plant-type file of plant slot `slot` (1-based) in the scene's plant-management file,
    the same in every cell or refused: a canonical id `<name>_<slot>` names one file."""
    slots = plant_slots(deck, rs.scenes[scene].plant_management)
    names = {cell: s[slot - 1] for cell, s in slots.items() if len(s) >= slot}
    if not names:
        raise KeyError(f"no cell of {rs.scenes[scene].plant_management} has a plant slot {slot}")
    distinct = set(names.values())
    if len(distinct) > 1:
        raise ValueError(f"plant slot {slot} reads different files in different cells {sorted(distinct)}; "
                         f"a parameter of slot {slot} would mean several plant types")
    return distinct.pop()

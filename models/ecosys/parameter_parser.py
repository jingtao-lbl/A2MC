"""Parser and in-place writer for ecosys's text input files (plant-type, soil, site, topography).

THE FORMAT, from the model's readers at commit 8e15619 and the field map
`docs/ecosys-knowledge-base/ecosys_input_fields_8e15619.yaml` (made from them):

  * Every input is read list-directed, `READ(unit,*)`: values are separated by blanks or commas,
    EACH READ STATEMENT STARTS A NEW LINE, a READ that needs more values than its line holds
    continues onto the next line, and values left over on the last line it consumed are dropped
    (the field map's `conventions.list_directed`). So a value is located by its READ statement
    (its RECORD) and its position within that READ, never by its token position on a line.
  * A plant-type file is 16 READs, 101 values in all (`readq.f:72-200`). The shipped samples
    carry one extra value on record 9, which the READ drops; it is kept, never written.
  * A soil file is a 20-value header, then one READ per variable, each consuming one value per
    layer NU..NM, a count the header gives (`readi.f:196-229`).
  * A site file is six READs: four of fixed length, then the column widths `DHI(NX)` and the row
    widths `DVI(NY)`, one value per column and per row of the grid (`readi.f:70-81`).
  * A topography file is two-line blocks to the end of the file, each the eight values
    `NH1 NV1 NH2 NV2 ASPX SL0 SLX DPTHSX` and then a soil file's name (`readi.f:158-159`).
  * Names beginning I to N are integers (no type declarations exist), and an integer slot must
    be written without a decimal point: `3.0` there is a read error.

THE MODEL READS BY POSITION, so a value is changed IN PLACE: the same token span, every other
character of the file left as it was (`write_values`).

`EcosysParameterParser().parse(path)` reads one file, of the kind given or recognised from its
content, and returns `{name: EcosysParameter}`. A VECTOR is one name holding several values: a soil
variable (a value per layer), a site file's widths (a value per column or row) and every field of a
topography file (a value per block). The canonical id of one of its values is `<name>_L<n>`, the
n-th layer, column, row or block.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

FIELD_MAP = Path(__file__).resolve().parents[2] / "docs" / "ecosys-knowledge-base" / "ecosys_input_fields_8e15619.yaml"
_TOKEN = re.compile(r"[^\s,]+")
_NUM = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eEdD][+-]?\d+)?$")
CATEGORY = {"plant_type": "plant_type", "soil": "soil", "site": "site", "topography": "topography"}
PLANT_TYPE_RECORDS = 16
SOIL_HEADER_VALUES = 20


@lru_cache(maxsize=1)
def field_map() -> Dict[str, Any]:
    import yaml
    with open(FIELD_MAP) as f:
        return yaml.safe_load(f)


def records_of(kind: str) -> List[Dict[str, Any]]:
    return field_map()["file_kinds"][kind]["records"]


@dataclass
class Token:
    line: int            # 0-based line in the file
    start: int           # character span of the value on that line
    end: int
    text: str


@dataclass
class EcosysParameter:
    name: str
    kind: str                         # plant_type, soil, site, topography
    file: str
    record: int                       # 1-based READ statement
    position: int                     # 1-based value within the READ (the first, for a per-layer record)
    values: List[float] = field(default_factory=list)   # NaN for a text field (a file name)
    tokens: List[Token] = field(default_factory=list)
    type: str = "real"
    units: Optional[str] = None
    meaning: str = ""
    read_at: str = ""
    constraint: Optional[Dict[str, Any]] = None
    per_layer: bool = False           # a vector: one value per soil layer, grid column or row, or topography block

    @property
    def value(self) -> float:
        return self.values[0]

    @property
    def category(self) -> str:
        return CATEGORY[self.kind]


def _line_tokens(line: str) -> List[Tuple[int, int, str]]:
    body = line.split("!")[0] if "!" in line else line
    return [(m.start(), m.end(), m.group()) for m in _TOKEN.finditer(body)]


def read_list_directed(lines: List[str], counts: List[int], first_line: int = 0) -> Tuple[List[List[Token]], int]:
    """Consume `counts[k]` values for READ k, each READ starting a new line. Returns the tokens of
    each READ and the line after the last one read. A short line continues onto the next; leftover
    tokens on a READ's last line are dropped, as Fortran does."""
    out: List[List[Token]] = []
    i = first_line
    for need in counts:
        got: List[Token] = []
        while len(got) < need:
            if i >= len(lines):
                raise ValueError(f"the file ends after {len(out)} READs; READ {len(out) + 1} needs {need} values")
            for s, e, t in _line_tokens(lines[i]):
                if len(got) == need:
                    break
                if "*" in t or "/" in t:
                    raise ValueError(f"line {i + 1}: '{t}' is a list-directed repeat or slash, which this parser does not read")
                got.append(Token(i, s, e, t))
            i += 1
        out.append(got)
    return out, i


def _number(tok: Token) -> float:
    if not _NUM.match(tok.text):
        raise ValueError(f"line {tok.line + 1}: '{tok.text}' is not a number")
    return float(tok.text.replace("d", "e").replace("D", "E"))


def detect_kind(path: Path, lines: List[str]) -> str:
    """The file kind from its first two lines: 11 type flags (plant type), a 20-value header
    (soil), 4 then 6 values (site), or 8 values then one name (topography)."""
    first = _line_tokens(lines[0]) if lines else []
    second = _line_tokens(lines[1]) if len(lines) > 1 else []
    n = len(first)
    if n == 11:
        return "plant_type"
    if n == SOIL_HEADER_VALUES:
        return "soil"
    if n == 4 and len(second) == 6:
        return "site"
    if n == 8 and len(second) == 1 and not _NUM.match(second[0][2]):
        return "topography"
    raise ValueError(f"{path}: cannot tell the file kind from its first two lines ({n} and {len(second)} values); pass kind=")


class EcosysParameterParser:
    """Reads one ecosys input file into `{name: EcosysParameter}` (no-arg constructor, `parse(path)`)."""

    def parse(self, param_file: Path, kind: Optional[str] = None) -> Dict[str, EcosysParameter]:
        path = Path(param_file)
        lines = path.read_text().replace("\r\n", "\n").replace("\r", "\n").split("\n")
        kind = kind or detect_kind(path, lines)
        if kind == "plant_type":
            return self._parse_fixed(path, lines, "plant_type")
        if kind == "soil":
            return self._parse_soil(path, lines)
        if kind == "site":
            return self._parse_site(path, lines)
        if kind == "topography":
            return self._parse_topography(path, lines)
        raise ValueError(f"'{kind}' is not a parameter file kind: plant_type, soil, site or topography")

    def _param(self, path: Path, kind: str, rec: Dict[str, Any], f: Dict[str, Any], toks: List[Token],
               vector: bool, record: Optional[int] = None) -> EcosysParameter:
        return EcosysParameter(
            name=f["name"], kind=kind, file=path.name, record=record or int(rec["record"]),
            position=int(f.get("position", 1)), values=[_number(t) if f.get("type") != "text" else float("nan") for t in toks],
            tokens=toks, type=f.get("type", "real"), units=f.get("units"), meaning=f.get("meaning", ""),
            read_at=f.get("read_at", ""), constraint=f.get("constraint"), per_layer=vector)

    def _parse_site(self, path: Path, lines: List[str]) -> Dict[str, EcosysParameter]:
        """Four fixed READs, then the column and row widths: as many values as each READ's first
        line holds, the grid's columns and rows (the runscript gives the counts; a READ that ran onto
        a second line is read as far as its first line here)."""
        recs = records_of("site")
        fixed, nxt = read_list_directed(lines, [len(r["fields"]) for r in recs[:4]])
        out: Dict[str, EcosysParameter] = {}
        for rec, rtoks in zip(recs[:4], fixed):
            for f in rec["fields"]:
                out[f["name"]] = self._param(path, "site", rec, f, [rtoks[int(f["position"]) - 1]], False)
        for rec in recs[4:6]:
            while nxt < len(lines) and not _line_tokens(lines[nxt]):
                nxt += 1
            n = len(_line_tokens(lines[nxt])) if nxt < len(lines) else 0
            if n == 0:
                raise ValueError(f"{path}: the file ends before site record {rec['record']}")
            (toks,), nxt = read_list_directed(lines, [n], first_line=nxt)
            out[rec["fields"][0]["name"]] = self._param(path, "site", rec, rec["fields"][0], toks, True)
        return out

    def _parse_topography(self, path: Path, lines: List[str]) -> Dict[str, EcosysParameter]:
        """Two-line blocks to the end of the file; each field is a vector with one value per block."""
        line1, line2 = records_of("topography")[:2]
        nf = len(line1["fields"])
        per: Dict[str, List[Token]] = {f["name"]: [] for f in line1["fields"] + line2["fields"]}
        i = 0
        while i < len(lines):
            if not _line_tokens(lines[i]):
                i += 1
                continue
            (toks,), i = read_list_directed(lines, [nf], first_line=i)
            for f, t in zip(line1["fields"], toks):
                per[f["name"]].append(t)
            name = _line_tokens(lines[i]) if i < len(lines) else []
            if not name:
                raise ValueError(f"{path}: a block ends at line {i} with no soil file name")
            s, e, t = name[0]
            per[line2["fields"][0]["name"]].append(Token(i, s, e, t))
            i += 1
        out: Dict[str, EcosysParameter] = {}
        for rec, f in [(line1, f) for f in line1["fields"]] + [(line2, f) for f in line2["fields"]]:
            ff = dict(f, type="text") if rec is line2 else f
            out[f["name"]] = self._param(path, "topography", rec, ff, per[f["name"]], True,
                                         record=1 if rec is line1 else 2)
        return out

    def _parse_fixed(self, path: Path, lines: List[str], kind: str) -> Dict[str, EcosysParameter]:
        recs = records_of(kind)
        counts = [int(r.get("values_consumed") or len(r["fields"])) for r in recs]
        toks, _ = read_list_directed(lines, counts)
        out: Dict[str, EcosysParameter] = {}
        for rec, rtoks in zip(recs, toks):
            for f in rec["fields"][: len(rtoks)]:
                t = rtoks[int(f["position"]) - 1]
                out[f["name"]] = EcosysParameter(
                    name=f["name"], kind=kind, file=path.name, record=int(rec["record"]),
                    position=int(f["position"]), values=[_number(t)], tokens=[t], type=f.get("type", "real"),
                    units=f.get("units"), meaning=f.get("meaning", ""), read_at=f.get("read_at", ""),
                    constraint=f.get("constraint"))
        return out

    def _parse_soil(self, path: Path, lines: List[str]) -> Dict[str, EcosysParameter]:
        recs = records_of("soil")
        head, nxt = read_list_directed(lines, [SOIL_HEADER_VALUES])
        out: Dict[str, EcosysParameter] = {}
        hdr = recs[0]
        for f in hdr["fields"]:
            t = head[0][int(f["position"]) - 1]
            out[f["name"]] = EcosysParameter(
                name=f["name"], kind="soil", file=path.name, record=1, position=int(f["position"]),
                values=[_number(t)], tokens=[t], type=f.get("type", "real"), units=f.get("units"),
                meaning=f.get("meaning", ""), read_at=f.get("read_at", ""), constraint=f.get("constraint"))
        nlayers = self.soil_layers(out)
        body, _ = read_list_directed(lines, [nlayers] * (len(recs) - 1), first_line=nxt)
        for rec, rtoks in zip(recs[1:], body):
            f = rec["fields"][0]
            out[f["name"]] = EcosysParameter(
                name=f["name"], kind="soil", file=path.name, record=int(rec["record"]), position=1,
                values=[_number(t) for t in rtoks], tokens=rtoks, type=f.get("type", "real"),
                units=f.get("units"), meaning=f.get("meaning", ""), read_at=f.get("read_at", ""),
                constraint=f.get("constraint"), per_layer=True)
        return out

    @staticmethod
    def soil_layers(header: Dict[str, EcosysParameter]) -> int:
        """NM-NU+1, the layers each per-layer record reads: NU=NUI and NM=NJ+NL1 (readi.f:218-229)."""
        try:
            nu = int(header["NUI"].value)
            nm = int(header["NJ"].value) + int(header["NL1"].value)
        except KeyError as e:
            raise KeyError(f"the soil header in the field map has no {e}; cannot count the layers") from None
        if nm < nu:
            raise ValueError(f"soil header gives NM={nm} below NU={nu}")
        return nm - nu + 1


def split_id(canonical_id: str, params: Dict[str, EcosysParameter]) -> Tuple[str, Optional[int]]:
    """(name, 1-based layer or None) for a canonical id: a name, or `<name>_L<layer>` for one layer."""
    if canonical_id in params:
        return canonical_id, None
    m = re.match(r"^(.*)_L(\d+)$", canonical_id)
    if m and m.group(1) in params and params[m.group(1)].per_layer:
        return m.group(1), int(m.group(2))
    raise KeyError(f"'{canonical_id}' names no value of this file")


def format_value(value: float, typ: str) -> str:
    if typ == "text":
        raise ValueError("a text field (a file name) is not written as a number")
    if typ == "integer":
        if abs(value - round(value)) > 1e-9:
            raise ValueError(f"{value} is not a whole number, and this slot is an integer")
        return str(int(round(value)))
    s = f"{value:.7G}"
    return s if any(c in s for c in ".E") else s + "."


def write_values(src: Path, edits: Dict[str, float], dst: Path, kind: Optional[str] = None) -> None:
    """Copy `src` to `dst` with each edited value written into its own token span, nothing else
    changed. An edit names a parameter, or one layer of a per-layer soil variable (`<name>_L<n>`)."""
    src, dst = Path(src), Path(dst)
    raw = src.read_bytes().decode()
    params = EcosysParameterParser().parse(src, kind=kind)
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.replace("\r\n", "\n").split("\n")
    spans: Dict[int, List[Tuple[int, int, str]]] = {}
    for cid, value in edits.items():
        name, layer = split_id(cid, params)
        p = params[name]
        if p.per_layer and layer is None:
            raise ValueError(f"'{cid}' has {len(p.values)} layer values; give the layer, as {name}_L<n>")
        if layer and not 1 <= layer <= len(p.tokens):
            raise IndexError(f"'{cid}': layer {layer} is outside 1..{len(p.tokens)}")
        tok = p.tokens[(layer - 1) if layer else 0]
        spans.setdefault(tok.line, []).append((tok.start, tok.end, format_value(float(value), p.type)))
    for i, edits_on_line in spans.items():
        line = lines[i]
        for s, e, text in sorted(edits_on_line, reverse=True):
            line = line[:s] + text + line[e:]
        lines[i] = line
    dst.write_bytes(nl.join(lines).encode())

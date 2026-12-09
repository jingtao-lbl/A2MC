"""ATS output parser — the calibration-target surface.

ATS does NOT write NetCDF history tapes. Its calibration-target channel is the deck's
``observations`` block, which declares delimited-text time-series files. A target therefore
has to be **pre-declared** in the deck; ATS will not emit an undeclared variable. The deck
also chooses each file's NAME (``observation output filename``, any extension: ``.dat``,
``.csv``, ...) and its column DELIMITER (``delimiter``, default ","), so nothing here keys on
either; see ``read_observation_header``.

So the ``observations`` block is the REQUESTED output surface -- what a given deck writes to
its observation files and therefore what A2MC can score today. It is NOT the model's available output
surface: ATS also has a ``visualization`` block that dumps a domain's whole State (no field
list -- see coordinator.cc:196-220), so the available fields are the State set (evaluators +
PK primaries, ~39 in the oakharbor transect deck vs its 9 observations). Adding a field to
``observations`` is a one-line deck edit, so "not currently requested" is not "unavailable".
Corrected 2026-08-01 -- an earlier docstring called this the authoritative inventory; see
memory/dev_logs_adapterkitats/20260801j. The requested surface is the ``observations`` block of an input
deck. This parser reads it into the uniform output-record shape:

    {
        "surface-total_evapotranspiration": {
            "name": "surface-total_evapotranspiration",
            "dimensions": ["time"],
            "units": "",
            "long_name": "surface-total_evapotranspiration",
            "category": "evapotranspiration",
            "region": "surface domain",
            "functional": "average",
            "location": "cell",
            "output_filename": "water_balance.dat",
        },
        ...
    }

``parse()`` dispatches on file suffix:
    * ``.cdl``       -> the source-derived registry of AVAILABLE fields
    * ``.xml`` deck  -> read the ``observations`` block (the primary, authoritative path)
    * anything else  -> an observation file: read its header columns (a completed run's output)

Contract: no-arg ``__init__`` + ``parse(file_path)``. Grounded in real decks under
``models/ats/tests/fixtures/`` (oakharbor_transect emits ``water_balance.dat``).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .parameter_parser import iter_parameters

_UNIT_RE = re.compile(r"\[([^\]]+)\]")

# The first line ATS writes into every observation file, whatever the deck named it
# (amanzi src/state/UnstructuredObservations.cc InitFile_). A reader keys on this line,
# never on a file suffix: the name is the deck's choice, and a case directory can hold
# other `.dat` files (a geochemistry database, for one) that are not observations.
OBSERVATION_FILE_SIGNATURE = "# Observation File:"

_QUOTED_RE = re.compile(r'"([^"]*)"')


def is_observation_file(path: Path) -> bool:
    """True when ``path`` begins with the line ATS writes at the top of an observation file."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(len(OBSERVATION_FILE_SIGNATURE))
    except OSError:
        return False
    return head == OBSERVATION_FILE_SIGNATURE.encode()


def read_observation_header(path: Path) -> Tuple[List[str], str, int]:
    """Return ``(column labels, delimiter, header line count)`` of an ATS observation file.

    ATS writes ``#`` comment lines, then ONE header row of double-quoted column labels joined
    by the deck's ``delimiter``, then data rows joined by the same delimiter (writer:
    ``UnstructuredObservations::InitFile_`` and ``Write_``). The labels are read as the quoted
    strings, so a label containing spaces survives a space delimiter; the delimiter is the text
    between the first two labels. A one-column file has nothing to read it from and gets the
    writer's default ",". A header with no quotes (not this writer's format) is split on "," if
    it has one, else on whitespace. The count is the number of lines before the first data row.
    """
    labels: List[str] = []
    delimiter = ","
    n_header = 0
    with open(path, "r") as fh:
        for line in fh:
            n_header += 1
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            quoted = _QUOTED_RE.findall(s)
            if quoted:
                labels = quoted
                gap = re.match(r'"[^"]*"(.*?)"', s)
                if gap:
                    delimiter = gap.group(1)
            elif "," in s:
                labels = [c.strip() for c in s.split(",")]
            else:
                labels, delimiter = s.split(), " "
            break
    return labels, delimiter, n_header


def read_observation_meta(path: Path) -> List[Dict[str, Any]]:
    """Per observable, from the file's own header blocks: name, region, variable, vectors.

    ATS writes, for each observable, `# Observation Name:`, `# Region:`, `# Reduction:`,
    `# Variable:` and `# Number of Vectors:` lines (amanzi src/state/UnstructuredObservations.cc
    191-206), so the file itself says which field over which region each column is. The first
    block is the time column, with a name only.
    """
    blocks: List[Dict[str, Any]] = []
    with open(path, "r") as fh:
        for line in fh:
            s = line.strip()
            if not s.startswith("#"):
                break
            body = s.lstrip("#").strip()
            for key, field in (("Observation Name:", "name"), ("Region:", "region"),
                               ("Reduction:", "reduction"), ("Variable:", "variable"),
                               ("Number of Vectors:", "vectors")):
                if body.startswith(key):
                    val = body[len(key):].strip()
                    if field == "name":
                        blocks.append({"name": val})
                    elif blocks:
                        blocks[-1][field] = int(val) if field == "vectors" and val.isdigit() else val
    return blocks


def observation_column_name(label: str) -> str:
    """A column label with its ``[units]`` removed: the name a target asks for."""
    return _UNIT_RE.sub("", label).strip()


def split_observation_row(line: str, delimiter: str) -> List[str]:
    """Split one data row of an observation file on the delimiter its header row uses."""
    if delimiter.strip() == "":
        return line.split()
    return [f.strip() for f in line.strip().split(delimiter)]

# Registry-CDL declaration + attribute lines. The name class allows '-' because ATS field
# names carry a domain prefix (`surface-water_table_depth`), which is why the FATES CDL
# parser (`(\w+)`) cannot be reused here.
_CDL_VAR_RE = re.compile(r'^\s+(?:float|double|int)\s+([A-Za-z][\w\-]*)\(([^)]*)\)\s*;')
_CDL_ATTR_RE = re.compile(r'^\s+:(\w+)\s*=\s*"([^"]*)"')

# Keyword -> output category, matched against the ATS field name.
_CATEGORY_RULES = (
    ("evapotranspiration", "evapotranspiration"),
    ("evaporation", "evapotranspiration"),
    ("transpiration", "evapotranspiration"),
    ("water_table", "water_table"),
    ("ponded_depth", "surface_water"),
    ("surface-water_flux", "runoff"),
    ("runoff", "runoff"),
    ("water_content", "water_storage"),
    ("water_source", "water_flux"),
    ("subsurface_flux", "water_flux"),
    ("saturation", "saturation"),
    ("pressure", "pressure"),
    ("temperature", "thermal"),
    ("snow", "snow"),
    ("precipitation", "forcing"),
)


def _classify(field: str) -> str:
    f = field.lower()
    for kw, cat in _CATEGORY_RULES:
        if kw in f:
            return cat
    return ""


class ATSOutputParser:
    """Parses the ATS observation surface into a uniform dict of output records."""

    def parse(self, output_file: Path) -> Dict[str, Dict[str, Any]]:
        output_file = Path(output_file)
        suffix = output_file.suffix.lower()
        if suffix == ".cdl":
            return self._parse_cdl(output_file)
        if suffix == ".xml":
            return self._parse_xml_observations(output_file)
        return self._parse_observation_file(output_file)

    # ---- Authoritative path: the source ∪ deck registry CDL ----

    def _parse_cdl(self, cdl: Path) -> Dict[str, Dict[str, Any]]:
        """Read `ats_output_info_<commit>.cdl` — the AVAILABLE surface.

        Built by `scripts/extract_ats_outputs.py` as the union of the model's own field
        keys (every `Keys::readKey` default literal) and each reference deck's evaluators
        and PK primaries. This is the menu a calibration target can be chosen FROM; the
        `.xml` path below is what one deck currently REQUESTS. Conflating the two is what
        made A2MC believe ATS had 9 outputs (dev logs 20260801j / 20260801m).

        Deliberately hand-rolled rather than reusing `rag.output_parser.FATESOutputParser`:
        its variable-declaration regex is `(\\w+)`, which cannot match an ATS field name
        carrying a domain prefix (`surface-water_table_depth`).
        """
        records: Dict[str, Dict[str, Any]] = {}
        current: str = ""
        for line in cdl.read_text().splitlines():
            m = _CDL_VAR_RE.match(line)
            if m:
                current = m.group(1)
                records[current] = {
                    "name": current,
                    "dimensions": [d.strip() for d in m.group(2).split(",")],
                    "units": "",
                    "long_name": current,
                    "category": _classify(current),
                    "region": "",
                    "functional": "",
                    "location": "",
                    "output_filename": "",
                    # Registry-specific, and the reason this file exists:
                    "provenance": "",
                    "status": "",
                }
                continue
            m = _CDL_ATTR_RE.match(line)
            if m and current:
                key, val = m.group(1), m.group(2)
                if key in ("units", "long_name", "category", "provenance", "status",
                           "domain", "domain_hint", "decks", "instantiates",
                           "instantiated_as", "deck_key_params"):
                    records[current][key] = val
                elif key == "pk_primary":
                    records[current]["pk_primary"] = val == "true"
        return records

    # ---- Primary path: the deck's observations block ----

    def _parse_xml_observations(self, deck: Path) -> Dict[str, Dict[str, Any]]:
        root = ET.parse(deck).getroot()

        # Group the flat (path, Parameter) stream by the enclosing observation sub-list,
        # so each observation entry's variable/region/functional/location travel together.
        # An observation entry is the deepest ParameterList that carries a "variable" leaf.
        entries: Dict[str, Dict[str, str]] = {}
        filename_by_path: Dict[str, str] = {}
        for path, p in iter_parameters(root):
            joined = "/".join(path)
            name = p.get("name", "")
            val = (p.get("value") or "").strip()
            # Only look inside an "observations" section.
            if "observations" not in joined.lower():
                continue
            if name == "observation output filename":
                filename_by_path[joined] = val
            if name in ("variable", "region", "functional", "location name"):
                entries.setdefault(joined, {})[name] = val

        # Resolve each entry's output filename = nearest ancestor path that declared one.
        def _filename_for(entry_path: str) -> str:
            best = ""
            best_len = -1
            for fpath, fname in filename_by_path.items():
                if entry_path == fpath or entry_path.startswith(fpath + "/"):
                    if len(fpath) > best_len:
                        best, best_len = fname, len(fpath)
            return best

        records: Dict[str, Dict[str, Any]] = {}
        for entry_path, fields in entries.items():
            variable = fields.get("variable")
            if not variable:
                continue
            region = fields.get("region", "")
            key = variable if variable not in records else f"{variable} [{region}]"
            records[key] = {
                "name": variable,
                "dimensions": ["time"],
                "units": "",
                "long_name": variable,
                "category": _classify(variable),
                "region": region,
                "functional": fields.get("functional", ""),
                "location": fields.get("location name", ""),
                "output_filename": _filename_for(entry_path),
            }
        return records

    # ---- Secondary path: a completed run's observation file header ----

    def _parse_observation_file(self, obs: Path) -> Dict[str, Dict[str, Any]]:
        """Read the column names of an ATS observation file, whatever the deck named it.

        This is a completed-run reader; the authoritative inventory comes from the deck
        (``_parse_xml_observations``). Header format: ``read_observation_header``.
        """
        header_cols, _, _ = read_observation_header(obs)

        records: Dict[str, Dict[str, Any]] = {}
        for col in header_cols:
            if not col:
                continue
            m = _UNIT_RE.search(col)
            units = m.group(1).strip() if m else ""
            name = observation_column_name(col)
            records[name] = {
                "name": name,
                "dimensions": ["time"],
                "units": units,
                "long_name": col,
                "category": _classify(name),
                "region": "",
                "functional": "",
                "location": "",
                "output_filename": Path(obs).name,
            }
        return records

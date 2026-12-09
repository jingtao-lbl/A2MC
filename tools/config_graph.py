#!/usr/bin/env python
"""Who SETS and who READS an A2MC_* configuration variable — the repo's own config graph.

visibility: public

A variable's meaning lives in its READERS, not in its declaration or its name, so the question this
answers is "what consumes this, and what sets it". It is the derived half of A2MC's configuration
graph: it finds the setters and readers in the code; what each variable means is written by hand
elsewhere (plan 20261112e, Part 3).

    python tools/config_graph.py --var A2MC_N_SAMPLES     # one variable, fully
    python tools/config_graph.py --orphans                # read but never set, and vice versa
    python tools/config_graph.py --like N_SAMPLES         # candidate duplicate names
    python tools/config_graph.py --limits                 # what no name pattern here can classify
    python tools/config_graph.py --concept A2MC_MODEL_BINARY   # each model's binding and the readers
    python tools/config_graph.py --model ecosim           # what one model's files set and read
    python tools/config_graph.py --category paths         # one category, with meanings
    python tools/config_graph.py --staged                 # pre-commit check 10, on the staged change

The meanings come from the configuration graph `tools/generate_config_graph.py` writes (the private
one when present); the setters and readers are found here.

`--staged` is pre-commit check 10. For each `A2MC_*` name an added code line writes, and that its file
did not already use, it looks the name up in the graph's sources (the two data files, each model's
spec bindings, the retired-name table), with no scan of the repository, and says: bind a concept
member in its model's spec; use the shared name for a model-prefixed name whose remainder is a shared
variable; use a retired name's successor; or add an unknown name to a data file, listing the known
names that share its tail. A name the graph accounts for prints nothing.

WHAT COUNTS. Code is every tracked `.py` and shell file outside `tests/` (`--include-tests` adds
them), including a case's `config/`, `case_template/` and `scripts/`; a log, a document, a record of
a past run (`use_cases/<Model>_<Case>/memory/...`) or a data file is a RECORD, counted separately and never
as a consumer. A comment line is a mention, not a read or a set.
  * Python reads: `os.environ.get(`, `os.environ[...]`, `getenv(`, the repository's helpers
    (`_env(`, `env(`, `_env_path(`, `_limit_from_env(`, `_bool_env_or_case(`, `limit_from_config(`),
    a config mapping's `config.get(`, `cfg.get(`, `env.get(`, and a subscript read of `env[...]`,
    `config[...]` or `cfg[...]`.
  * Python sets: `os.environ[...] =`, `os.environ.setdefault(`, and a subscript assignment.
  * Shell: an assignment, at the start of a line or after `;`, `&&`, `||`, `)`, `then`, `else`
    or `do`; and `$VAR` or `${VAR...}` as a read. `FOO=${FOO:-x}` is a set, not a read.
  * A configuration concept read through `concept_value(`, `ModelBackend.concept(` or
    `concept_from_env(` with a role name: a read of `A2MC_MODEL_<ROLE>`. The roles are read from
    `CONCEPT_ROLES` in `models/base.py`, so a role added there is counted here without an edit.

KNOWN LIMITS, which `--limits` lists from the code rather than hiding:
  * a name built at run time (`f"A2MC_{...}"`, `"A2MC_" + x`, `A2MC_${x}`);
  * a name held in a list, tuple or dict and read in a loop, such as the retired-name table in
    `tools/retired_names.py`, `SECONDARY_ENV_NAMES` in `scripts/create_adapter_parameter_sample.py`
    and the variable array in `tools/ensemble_auto_monitor.sh`: listed as named but unclassified;
  * a read call split across lines, with the name on a later line (`models/pflotran/datasets.py`):
    listed the same way.

ENUMERATION is one `git grep -n -I` over tracked files, for lines naming `A2MC_` or calling a concept lookup (index-based, never a filesystem walk: a
hard rule on this machine's shared filesystems), which takes about a second.

INTERPRETER: the project environment (`~/a2mc_env/bin/python`, Python 3.7 or later). The system
`python3` on Perlmutter is 3.6 and cannot run it; the pre-commit hook starts it with the project's.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import ast
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

VAR = re.compile(r"\bA2MC_[A-Z0-9_]+\b")
_V = r"(A2MC_[A-Z0-9_]+)"
_Q = r"""\s*["']""" + _V + r"""["']"""

#: A shell write: `export FOO=`, `FOO=`, `local FOO=`, at the start of a line or after a separator.
SET_SH = re.compile(r"(?:^|[;&|)]|\bthen\b|\belse\b|\bdo\b)\s*(?:export\s+|local\s+|readonly\s+)?"
                    + _V + r"\s*=(?!=)")
#: A shell read: $FOO or ${FOO...}
READ_SH = re.compile(r"\$\{?(A2MC_[A-Z0-9_]+)")
#: A Python read through a call. One capture group, the name.
READ_PY = re.compile(
    r"""(?:environ(?:\.get)?\s*[\(\[]|getenv\s*\(|\b_env\s*\(|(?<![\w.])env\(|\b_env_path\("""
    r"""|\b_limit_from_env\(|\b_bool_env_or_case\(|\blimit_from_config\("""
    r"""|\bconfig\.get\(|\bcfg\.get\(|\benv\.get\()""" + _Q)
#: A Python read through a subscript of a config mapping (not followed by an assignment).
READ_PY_SUB = re.compile(r"""\b(?:env|config|cfg)\[""" + _Q + r"""\s*\](?!\s*=[^=])""")
#: A Python write: os.environ["FOO"] = / os.environ.setdefault("FOO" / env|config|cfg["FOO"] =
SET_PY = re.compile(r"""environ(?:\[["'](A2MC_[A-Z0-9_]+)["']\]\s*=|\.setdefault\(\s*["'](A2MC_[A-Z0-9_]+)["'])""")
SET_PY_SUB = re.compile(r"""\b(?:env|config|cfg)\[""" + _Q + r"""\s*\]\s*=(?!=)""")
#: A configuration concept read by role: concept_value(cfg, spec, "BINARY"), self.concept(cfg, "BINARY"),
#: concept_from_env("pflotran", "BINARY"). The first upper-case string literal in the call is the role.
CONCEPT_CALL = re.compile(
    r"""\b(?:concept|concept_value|concept_from_env)\((?:[^()"']|"[^"]*"|'[^']*'|\([^()]*\))*?["']([A-Z][A-Z0-9_]*)["']""")
#: A name built at run time: a known limit.
DYNAMIC = re.compile(r"""(?:f["']A2MC_\{|["']A2MC_["']\s*\+|["']A2MC_%s|A2MC_\$\{|A2MC_\{[a-z])""")
#: A quoted name in Python code: whatever the patterns above did not classify is listed as a limit.
QUOTED = re.compile(r"""["']""" + _V + r"""["']""")

#: Files that RECORD rather than DEFINE: a log quoting a variable is not a consumer.
RECORD_PREFIXES = ("memory/", "docs/", ".claude_memory/", "use_cases/")
RECORD_SUFFIXES = (".md", ".json", ".txt", ".yaml", ".yml", ".csv")
#: Case code: a case's config, run files and script templates (a past run's copy is a record).
CASE_CODE = re.compile(r"^use_cases/[^/]+/(?:config|case_template|scripts)/")
#: The tool's own fixtures and every test's props would otherwise be counted as consumers.
TEST_PREFIXES = ("tests/",)


def concept_roles(repo: Path = None) -> tuple:
    """`CONCEPT_ROLES` from `models/base.py`, parsed rather than imported (no model code runs)."""
    path = (repo or REPO) / "models" / "base.py"
    try:
        tree = ast.parse(path.read_text())
    except (OSError, SyntaxError):
        return ()
    for node in tree.body:
        target = getattr(node, "target", None) or (node.targets[0] if isinstance(node, ast.Assign) else None)
        if getattr(target, "id", None) == "CONCEPT_ROLES" and isinstance(node.value, ast.Tuple):
            return tuple(e.value for e in node.value.elts if isinstance(e, ast.Constant))
    return ()


def parse_spec(text: str) -> tuple:
    """(config_bindings, config_not_applicable) from a model spec's source, parsed, never run."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}, {}
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg in ("config_bindings", "config_not_applicable"):
            try:
                found[node.arg] = dict(ast.literal_eval(node.value))
            except (ValueError, SyntaxError, TypeError):
                found[node.arg] = {}
    return found.get("config_bindings", {}), found.get("config_not_applicable", {})


def spec_tables(repo: Path = None) -> dict:
    """{model directory: (config_bindings, config_not_applicable)} for every tracked
    `models/<name>/spec.py` that declares either, the template's included."""
    repo = repo or REPO
    try:
        out = subprocess.run(["git", "ls-files", "--", "models/*/spec.py"], cwd=repo,
                             capture_output=True, text=True, timeout=30).stdout.splitlines()
    except (OSError, subprocess.SubprocessError):
        out = []
    paths = [p for p in out if p.count("/") == 2]
    if not paths:                          # not a git checkout: the one models/ level, on disk
        paths = sorted(str(p.relative_to(repo)) for p in (repo / "models").glob("*/spec.py"))
    tables = {}
    for rel in paths:
        try:
            b, na = parse_spec((repo / rel).read_text())
        except OSError:
            continue
        if b or na:
            tables[rel.split("/")[1]] = (b, na)
    return tables


#: The onboarded adapter models: every model package whose spec declares configuration bindings, the
#: template excepted. Derived, so a model onboarded later is counted without an edit here.
MODELS = tuple(sorted(m for m in spec_tables() if not m.startswith("_")))

def layer_of(path: str) -> str:
    """The layer a setter belongs to, from its path."""
    if path == "a2mc_noncime_config.sh":
        return "machine config (non-CIME)"
    if path == "a2mc_config.sh":
        return "machine config (CIME)"
    if re.match(r"^use_cases/(TEMPLATE|[^/]+_template)/config/", path):
        return "template site config"
    if re.match(r"^use_cases/[^/]+/config/[^/]*_config_r\d+\.sh$", path):
        return "round wrapper"
    if re.match(r"^use_cases/[^/]+/config/[^/]+\.sh$", path):
        return "site config"
    if re.match(r"^models/[^/]+/runtemplates/", path):
        return "run template"
    if path.endswith(".py"):
        return "set at run time"
    return "script or job file"

def model_of(path: str) -> str:
    """The model a consumer belongs to, from its path; A2MC-level otherwise."""
    m = re.match(r"^models/([^/]+)/", path)
    if m and m.group(1) in MODELS:
        return m.group(1)
    m = re.match(r"^use_cases/([A-Za-z]+)[-_]", path)
    if m:
        return {"EcoSIM": "ecosim", "PFLOTRAN": "pflotran", "ATS": "ats", "ELM": "fates"}.get(m.group(1), "A2MC")
    return "A2MC"


def tracked_files(include_tests: bool = False) -> list:
    out = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, timeout=60)
    files = [f for f in out.stdout.splitlines() if f]
    return files if include_tests else [f for f in files if not f.startswith(TEST_PREFIXES)]


def is_record(path: str) -> bool:
    """Documentation, state or a past run's copy, not code. Kept separate rather than dropped."""
    if path.endswith((".py", ".sh")):
        return path.startswith("use_cases/") and not CASE_CODE.match(path)
    if CASE_CODE.match(path) and not path.endswith(RECORD_SUFFIXES):
        return False                       # a case's job script or run template with another suffix
    return path.endswith(RECORD_SUFFIXES) or path.startswith(RECORD_PREFIXES)


def grep_rows(include_tests: bool = False) -> list:
    """(path, line number, text) for every tracked line naming A2MC_ or calling a concept lookup,
    from one `git grep`."""
    cmd = ["git", "grep", "-n", "-I", "-e", "A2MC_", "-e", "concept(", "-e", "concept_value(",
           "-e", "concept_from_env(", "--", "."]
    if not include_tests:
        cmd.append(":(exclude)tests/")
    out = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True, errors="ignore", timeout=120)
    rows = []
    for ln in out.stdout.splitlines():
        path, num, text = ln.split(":", 2)
        rows.append((path, int(num), text))
    return rows


def file_rows(files: list) -> list:
    """The same rows read from the given files: the entry point for a scan of a temporary tree."""
    rows = []
    for rel in files:
        try:
            text = (REPO / rel).read_text(errors="ignore")
        except (OSError, UnicodeDecodeError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if "A2MC_" in line or "concept(" in line or "concept_value(" in line or "concept_from_env(" in line:
                rows.append((rel, i, line))
    return rows


def classify(path: str, line: str, roles: tuple):
    """(sets, reads) named on one code line."""
    sets, reads = set(), set()
    if path.endswith(".py"):
        for m in SET_PY.finditer(line):
            sets.add(m.group(1) or m.group(2))
        sets |= set(SET_PY_SUB.findall(line))
        reads = set(READ_PY.findall(line)) | set(READ_PY_SUB.findall(line))
        reads |= {f"A2MC_MODEL_{r}" for r in CONCEPT_CALL.findall(line) if r in roles}
    else:
        sets |= set(SET_SH.findall(line))
        reads = set(READ_SH.findall(line))
    return sets, reads - sets


def scan_rows(rows: list, roles: tuple = None):
    """-> {var: {"set": [(path,line,text)], "read": [...], "record": [...]}}"""
    roles = concept_roles() if roles is None else roles
    g = defaultdict(lambda: {"set": [], "read": [], "record": []})
    for rel, i, line in rows:
        hit = line.strip()[:150]
        if is_record(rel) or line.lstrip().startswith("#"):     # a comment mentions; it does not read
            for v in set(VAR.findall(line)):
                g[v]["record"].append((rel, i, hit))
            continue
        sets, reads = classify(rel, line, roles)
        for v in sets:
            g[v]["set"].append((rel, i, hit))
        for v in reads:
            g[v]["read"].append((rel, i, hit))
    return g


def scan(files: list):
    """Scan the given files (paths relative to REPO)."""
    return scan_rows(file_rows(files))


def limits(rows: list, roles: tuple = None) -> dict:
    """The code lines no pattern here can classify: names built at run time, and quoted names
    in Python code that are neither read nor set on their line (a list, a table, a split call)."""
    roles = concept_roles() if roles is None else roles
    out = {"built at run time": [], "named but not classified": []}
    for rel, i, line in rows:
        if is_record(rel) or line.lstrip().startswith("#"):
            continue
        if DYNAMIC.search(line):
            out["built at run time"].append((rel, i, line.strip()[:150]))
        if rel.endswith(".py"):
            sets, reads = classify(rel, line, roles)
            loose = set(QUOTED.findall(line)) - sets - reads
            if loose:
                out["named but not classified"].append((rel, i, line.strip()[:150]))
    return out


GRAPHS = (REPO / "docs" / "a2mc_graph_private" / "config_graph_private.json",
          REPO / "docs" / "a2mc_graph" / "config_graph.json")
#: The hand-written half of the configuration graph: the public data file (ships), the private one.
DATA_FILES = (REPO / "docs" / "a2mc_graph" / "config_data.yaml",
              REPO / "docs" / "a2mc_graph_private" / "config_data_private.yaml")


# ------------------------------------------------------------- a name newly written (pre-commit check 10)

def known_names(data: list = None, retired: dict = None) -> dict:
    """{name: (kind, facts)} for every name the configuration graph is built from.

    Read from the graph's SOURCES (the data files, each spec's bindings, the retired-name table), not
    from the generated JSON, which is stale in the very commit that adds a variable and its data entry
    together. kind is one of binding, concept, variable, retired, not configuration."""
    if data is None:
        import yaml
        data = [yaml.safe_load(p.read_text()) or {} for p in DATA_FILES if p.is_file()]
    if retired is None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import retired_names
        retired = {old: {"successor": new, "how": "refused at run time by tools/retired_names.py"}
                   for old, new in retired_names.RETIRED.items()}
    out = {}
    for d in data:
        for v, e in (d.get("variables") or {}).items():
            out[v] = ("variable", e)
        for v, e in (d.get("concepts") or {}).items():
            out[v] = ("concept", e)
        for v, e in (d.get("not_configuration") or {}).items():
            out[v] = ("not configuration", e if isinstance(e, dict) else {"why": e})
        for v, e in (d.get("retired") or {}).items():
            out[v] = ("retired", e)
    for v, e in retired.items():
        out[v] = ("retired", e)
    for m, (bindings, _) in spec_tables().items():
        for role, own in bindings.items():
            out[own] = ("binding", {"model": m, "role": role})
    return out


def model_prefix(name: str, tables: dict) -> tuple:
    """(model directory, the rest of the name) when `name` is `A2MC_<MODEL>_<REST>`, else (None, None)."""
    for m in sorted(tables, key=len, reverse=True):
        head = f"A2MC_{m.lstrip('_').upper()}_"
        if name.startswith(head) and len(name) > len(head):
            return m, name[len(head):]
    return None, None


ADD_TO_DATA = ("in no data file. Add it to docs/a2mc_graph/config_data.yaml with its category and meaning "
               "(docs/a2mc_graph_private/config_data_private.yaml when only the development harness or the "
               "CIME line uses it), then regenerate: python tools/generate_config_graph.py")


def similar(name: str, known: dict, tables: dict, limit: int = 8) -> list:
    """The known names that share the tail of `name`, with what each means: a duplicate shows here."""
    _, rest = model_prefix(name, tables)
    parts = (rest or name[len("A2MC_"):]).split("_")
    stem = "_".join(parts[-2:])
    hits = sorted(v for v in known if v != name and stem in v[len("A2MC_"):])
    if not hits:
        return [f"no name the graph knows contains {stem}."]
    out = [f"names the graph knows that contain {stem}, in case one is the same quantity:"]
    for v in hits[:limit]:
        kind, facts = known[v]
        if kind == "binding":
            what = f"{facts['model']}'s binding of A2MC_MODEL_{facts['role']}"
        elif kind == "retired":
            what = f"replaced by {facts['successor']}"
        else:
            what = facts.get("meaning") or facts.get("why") or ""
        out.append(f"  {v} ({kind})" + (f": {what}" if what else ""))
    if len(hits) > limit:
        out.append(f"  ... and {len(hits) - limit} more: python tools/config_graph.py --like {stem}")
    return out


def judge(name: str, path: str, known: dict, tables: dict, roles: tuple) -> list:
    """What check 10 says about `name`, newly written in `path`: [] when the graph accounts for it."""
    k = known.get(name)
    if k:
        kind, facts = k
        if kind != "retired" or path == "tools/retired_names.py":
            return []
        return [f"RETIRED: replaced by {facts['successor']} ({facts['how']}). New code uses "
                f"{facts['successor']}; the old name stays only where it is refused, or read as a "
                "fallback after its successor."]
    model, rest = model_prefix(name, tables)
    if model:
        bindings, na = tables[model]
        concept = f"A2MC_MODEL_{rest}"
        if rest in roles:
            if rest in bindings:
                return [f"models/{model}/spec.py already binds {concept} to {bindings[rest]}; this is a "
                        f"second name for the same concept. Use {bindings[rest]}, or change the binding."]
            if rest in na:
                return [f"models/{model}/spec.py declares {concept} not applicable ({na[rest].rstrip('.')}). A name "
                        "for it contradicts that: remove the name or the declaration."]
            return [f"a member of the concept {concept}, which models/{model}/spec.py does not bind. Bind "
                    f"it there (config_bindings[{rest!r}] = {name!r}) and set {concept} from it on the next "
                    "line of each site config; section 4 of the configuration card shows the other models."]
        shared = known.get(f"A2MC_{rest}")
        if shared and shared[0] in ("variable", "concept") and shared[1].get("category") != "modelonly":
            return [f"a per-model name for what may be the shared variable A2MC_{rest}: "
                    f"{shared[1].get('meaning')} If it is the same quantity, use the shared name; if only "
                    f"{model} has this quantity, declare it model-only (category modelonly) in "
                    "docs/a2mc_graph/config_data.yaml."]
    return [ADD_TO_DATA] + similar(name, known, tables)


def added_names(diff_text: str) -> list:
    """(path, line, name) for each A2MC_* name on an ADDED code line of a `git diff -U0`, the first per
    file and name. Tests, records and comment lines are skipped, as the extractor skips them, and so is a
    name ending in `_`, which is a prefix being matched rather than a variable."""
    out, seen, path, header, n = [], set(), None, False, 0
    for ln in diff_text.splitlines():
        if ln.startswith("diff --git "):
            path, header = None, True
            continue
        if ln.startswith("@@"):
            m = re.match(r"^@@ -\S+ \+(\d+)", ln)
            n, header = (int(m.group(1)) if m else 0), False
            continue
        if header:
            if ln.startswith("+++ "):
                path = ln[6:] if ln.startswith("+++ b/") else None
            continue
        if not ln.startswith("+"):
            continue
        text, n = ln[1:], n + 1
        if not path or path.startswith(TEST_PREFIXES) or is_record(path) or text.lstrip().startswith("#"):
            continue
        for v in VAR.findall(text):
            if not v.endswith("_") and (path, v) not in seen:
                seen.add((path, v))
                out.append((path, n - 1, v))
    return out


def staged_findings(diff_text: str, head_text, known: dict = None, tables: dict = None,
                    roles: tuple = None) -> list:
    """(path, line, name, [message lines]) for each name written by the diff that the graph does not
    account for and that its file did not already use at HEAD (`head_text(path)` gives that text)."""
    known = known_names() if known is None else known
    tables = spec_tables() if tables is None else tables
    roles = concept_roles() if roles is None else roles
    out = []
    for path, line, v in added_names(diff_text):
        said = judge(v, path, known, tables, roles)
        if said and not re.search(rf"\b{v}\b", head_text(path)):
            out.append((path, line, v, said))
    return out


def _head_text(path: str) -> str:
    r = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=REPO, capture_output=True, text=True,
                       errors="ignore", timeout=30)
    return r.stdout if r.returncode == 0 else ""


def show_staged() -> int:
    """Pre-commit check 10: what the configuration graph says about each A2MC_* name the staged change
    writes. Prints nothing when the graph accounts for every one; exits 2 when git cannot be read."""
    d = subprocess.run(["git", "diff", "--cached", "--no-renames", "-U0", "--diff-filter=ACMR"],
                       cwd=REPO, capture_output=True, text=True, errors="ignore", timeout=60)
    if d.returncode != 0:
        print(f"could not read the staged change: {d.stderr.strip()}", file=sys.stderr)
        return 2
    for path, line, v, said in staged_findings(d.stdout, _head_text):
        print(f"NEW config variable {v} ({path}:{line})")
        for s in said:
            print(f"  {s}")
    return 0


def load_graph():
    """The configuration graph (tools/generate_config_graph.py): the private one when present."""
    import json
    for p in GRAPHS:
        if p.is_file():
            d = json.loads(p.read_text())
            return {n["id"]: n for n in d["nodes"]}, d["links"]
    return {}, []


def describe(var: str, nodes: dict) -> None:
    """The graph's hand-written facts about one name, if it has any."""
    n = nodes.get(var)
    if not n:
        return
    if n["kind"] == "variable":
        print(f"  category: {n.get('category')}; layers: {', '.join(n.get('layers') or []) or 'none'}; "
              f"models: {', '.join(n.get('models') or [])}")
        print(f"  meaning: {n.get('meaning')}")
        if n.get("asked_by"):
            print(f"  asked by: {n['asked_by']}" + ("; required" if n.get("required") else ""))
    elif n["kind"] == "binding":
        print(f"  {n['model']}'s binding of the concept {n['concept']} (see --concept {n['concept']})")
    elif n["kind"] == "retired":
        print(f"  RETIRED: replaced by {n['successor']}; {n['how']}")
    elif n["kind"] == "concept":
        print(f"  concept: {n.get('meaning')}")


def show_var(g, var: str, quiet: bool = False) -> int:
    e = g.get(var)
    if not e:
        print(f"✘ {var}: no occurrence anywhere in tracked files", file=sys.stderr)
        return 1
    print(f"=== {var}")
    describe(var, load_graph()[0])
    for kind, label in (("set", "SET BY"), ("read", "READ BY")):
        rows = e[kind]
        print(f"  {label} ({len(rows)}):" if rows else f"  {label}: (none)")
        for rel, i, hit in rows:
            print(f"    {rel}:{i}")
            if not quiet:
                print(f"        {hit}")
    if e["record"] and not quiet:
        print(f"  mentioned in {len(e['record'])} record file(s) (logs/docs/state) — not consumers")
    if e["read"] and not e["set"]:
        print("  ⚠ READ but never SET in tracked files — relies on a default or the environment")
    if e["set"] and not e["read"]:
        print("  ⚠ SET but never READ — dead, read by something outside the repo, or read in a way "
              "listed by --limits")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--var", help="show setters and readers for one variable")
    ap.add_argument("--like", help="variables whose name contains this substring (duplicate hunt)")
    ap.add_argument("--orphans", action="store_true",
                    help="variables read-but-never-set or set-but-never-read")
    ap.add_argument("--concept", help="one concept variable: its meaning, each model's binding, its readers")
    ap.add_argument("--model", help="every variable the model's own files set or read")
    ap.add_argument("--category", help="every variable of a category in the configuration graph")
    ap.add_argument("--limits", action="store_true",
                    help="code lines naming a variable that no pattern here classifies")
    ap.add_argument("--staged", action="store_true",
                    help="pre-commit check 10: what the configuration graph says about each A2MC_* name "
                         "the staged change writes (no repository scan)")
    ap.add_argument("--quiet", action="store_true", help="paths only, no source lines")
    ap.add_argument("--include-tests", action="store_true",
                    help="also scan tests/ (off by default: fixture variables there are "
                         "read-but-never-set by design and inflate the orphan census)")
    a = ap.parse_args()

    if a.staged:
        return show_staged()

    rows = grep_rows(a.include_tests)
    g = scan_rows(rows)

    if a.var:
        return show_var(g, a.var, a.quiet)

    if a.concept:
        nodes, links = load_graph()
        n = nodes.get(a.concept)
        if not n or n["kind"] != "concept":
            print(f"no concept variable {a.concept!r} in the configuration graph", file=sys.stderr)
            return 1
        print(f"=== {a.concept}: {n.get('meaning')}")
        for l in links:
            if l["kind"] == "binds" and l.get("concept") == a.concept:
                own = l["target"]
                print(f"  {l['source']:9s} binds it as {own}, set in {len(g.get(own, {}).get('set', []))} place(s)")
            elif l["kind"] == "not_applicable" and l["target"] == a.concept:
                print(f"  {l['source']:9s} binds none: {l['why']}")
        rd = g.get(a.concept, {}).get("read", [])
        print(f"  READ BY ({len(rd)}):")
        for rel, i, _ in rd:
            print(f"    {rel}:{i}")
        return 0

    if a.model:
        names = sorted(v for v, e in g.items()
                       if any(model_of(p) == a.model for p, _, _ in e["set"] + e["read"]))
        print(f"=== {len(names)} variable(s) set or read by {a.model}'s own files (models/{a.model}/, its cases)")
        nodes = load_graph()[0]
        for v in names:
            kind = nodes.get(v, {}).get("kind", "")
            print(f"  {v:34s} {kind}")
        return 0

    if a.category:
        nodes = load_graph()[0]
        names = sorted(v for v, n in nodes.items() if n.get("category") == a.category)
        if not names:
            print(f"no variable in category {a.category!r}", file=sys.stderr)
            return 1
        for v in names:
            print(f"  {v:34s} {nodes[v].get('meaning')}")
        return 0

    if a.like:
        names = sorted(v for v in g if a.like.upper() in v)
        if not names:
            print(f"no variable name contains {a.like!r}", file=sys.stderr)
            return 1
        print(f"=== {len(names)} variable(s) whose name contains {a.like!r}")
        print("    (two names for ONE quantity is the shape this query looks for)")
        for v in names:
            print(f"  {v:34s} set:{len(g[v]['set']):2d}  read:{len(g[v]['read']):2d}")
        return 0

    if a.orphans:
        unset = sorted(v for v, e in g.items() if e["read"] and not e["set"])
        unread = sorted(v for v, e in g.items() if e["set"] and not e["read"])
        print(f"=== READ but never SET ({len(unset)}) — each relies on a default")
        for v in unset:
            print(f"  {v:34s} read in {len(g[v]['read'])} place(s)")
        print(f"\n=== SET but never READ ({len(unread)}) — dead, consumed outside the repo, or read "
              f"in a way listed by --limits")
        for v in unread:
            print(f"  {v:34s} set in {len(g[v]['set'])} place(s)")
        return 0

    if a.limits:
        for kind, found in limits(rows).items():
            print(f"=== {kind} ({len(found)})")
            for rel, i, hit in found:
                print(f"  {rel}:{i}" + ("" if a.quiet else f"\n      {hit}"))
        return 0

    print(f"{len(g)} A2MC_* variables in tracked files. Use --var / --like / --orphans / --limits.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

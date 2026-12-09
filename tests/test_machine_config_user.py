"""A2MC_MACH_USER is the user's HPC login username, recorded at setup, never a person's name or a fixed one.

visibility: public

WHAT IS UNDER TEST: `tools/whoami.py --mach-user` and `--set-mach-user`, the `A2MC_MACH_USER` block of
`a2mc_noncime_config.sh` sourced in a clean shell, and `Config.MACH_USER` in `tools/config.py`. The PI: the
HPC username "should also be answered by the interview", and is recorded per clone like the person's name
in `.me`, since each user's value belongs to their own clone. Both fallbacks used to be the developer's
account name.

Resolution order: $A2MC_MACH_USER, the clone's `.mach_user`, $USER, the login account of the process.

What would make these FAIL:
  * a recorded username not winning over $USER, or $A2MC_MACH_USER not winning over the record;
  * a fallback that is a fixed name, or the person's name (`.me`) used as the account;
  * `--set-mach-user` writing into the repository rather than the clone it runs in, or overwriting a
    different recorded value without `--force`.

Each recording test runs a COPY of whoami.py (and of the machine config) in a scratch tree, since
whoami.py writes beside its own repository root and this clone's `.mach_user` must not be touched.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import os
import pwd
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
ACCOUNT = pwd.getpwuid(os.getuid()).pw_name


def _tree(tmp_path: Path, record: str = None, me: str = None) -> Path:
    (tmp_path / "tools").mkdir()
    shutil.copy(REPO / "tools" / "whoami.py", tmp_path / "tools" / "whoami.py")
    shutil.copy(REPO / "a2mc_noncime_config.sh", tmp_path / "a2mc_noncime_config.sh")
    if record is not None:
        (tmp_path / ".mach_user").write_text(record + "\n")
    if me is not None:
        (tmp_path / ".me").write_text(me + "\n")
    return tmp_path


def _env(extra: dict) -> dict:
    return {"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin", **extra}


def _whoami(root: Path, *args, extra=None):
    return subprocess.run(["python3", str(root / "tools" / "whoami.py"), *args], env=_env(extra or {}),
                          capture_output=True, text=True, timeout=60)


def _sourced(root: Path, extra=None) -> str:
    r = subprocess.run(["bash", "-c", 'source ./a2mc_noncime_config.sh >/dev/null; printf "%s" "$A2MC_MACH_USER"'],
                       cwd=root, env=_env(extra or {}), capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_the_recorded_username_wins_over_user(tmp_path):
    root = _tree(tmp_path, record="ada123")
    assert _whoami(root, "--mach-user", extra={"USER": "someone_else"}).stdout.strip() == "ada123"
    assert _sourced(root, {"USER": "someone_else"}) == "ada123"


def test_an_explicit_a2mc_mach_user_wins_over_the_record(tmp_path):
    root = _tree(tmp_path, record="ada123")
    assert _whoami(root, "--mach-user", extra={"A2MC_MACH_USER": "explicit"}).stdout.strip() == "explicit"
    assert _sourced(root, {"A2MC_MACH_USER": "explicit"}) == "explicit"


def test_without_a_record_user_then_the_login_account(tmp_path):
    root = _tree(tmp_path)
    assert _sourced(root, {"USER": "acct"}) == "acct"
    assert _sourced(root) == ACCOUNT


def test_the_persons_name_is_never_the_username(tmp_path):
    """CONTROL: `.me` holds a name; with no record and no $USER the account is still the account."""
    root = _tree(tmp_path, me="Ada Lovelace")
    assert _sourced(root) == ACCOUNT != "Ada Lovelace"


def test_set_mach_user_writes_the_clone_and_refuses_to_overwrite(tmp_path):
    root = _tree(tmp_path)
    r = _whoami(root, "--set-mach-user", "ada123")
    assert r.returncode == 0 and (root / ".mach_user").read_text() == "ada123\n", r.stderr
    r = _whoami(root, "--set-mach-user", "bob456")
    assert r.returncode != 0 and (root / ".mach_user").read_text() == "ada123\n"
    r = _whoami(root, "--set-mach-user", "bob456", "--force")
    assert r.returncode == 0 and (root / ".mach_user").read_text() == "bob456\n"


def test_the_record_is_gitignored():
    r = subprocess.run(["git", "check-ignore", "-q", ".mach_user"], cwd=REPO)
    assert r.returncode == 0, ".mach_user would be committed and ship"


def test_config_mach_user_follows_the_same_order(monkeypatch):
    import importlib
    cfg = importlib.import_module("tools.config")
    monkeypatch.setenv("A2MC_MACH_USER", "explicit")
    assert cfg.config.MACH_USER == "explicit"
    monkeypatch.delenv("A2MC_MACH_USER")
    monkeypatch.setenv("USER", "acct")
    want = _whoami(REPO, "--mach-user", extra={"USER": "acct"}).stdout.strip()
    assert cfg.config.MACH_USER == want and want in ("acct", (REPO / ".mach_user").read_text().strip()
                                                if (REPO / ".mach_user").is_file() else "acct")


def test_no_literal_name_in_either_fallback():
    """The runtime tests above cannot see a fixed fallback on a machine whose own login account IS that
    name, which is why the old `${USER:-jingtao}` went unnoticed on the developer's machine. So read the
    source: the config's A2MC_MACH_USER block assigns only what whoami.py printed, and Config.MACH_USER holds no
    string but variable and file names."""
    import ast
    import re
    text = (REPO / "a2mc_noncime_config.sh").read_text()
    sets = re.findall(r"^\s*(?:\[ .* \] && )?export A2MC_MACH_USER=(.*)$", text, re.M)
    assert sets == ['"${_a2mc_mach_user}"'], sets
    tree = ast.parse((REPO / "tools" / "config.py").read_text())
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "MACH_USER")
    body = fn.body[1:] if isinstance(fn.body[0], ast.Expr) else fn.body          # the docstring aside
    consts = {n.value for stmt in body for n in ast.walk(stmt)
              if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert consts <= {"A2MC_MACH_USER", "_a2mc_whoami", "whoami.py", ""}, consts

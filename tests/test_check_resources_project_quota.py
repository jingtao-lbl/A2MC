# visibility: public
"""tools/check_resources.py --need-gb on a CFS project file system, read from `prjquota`.

`myquota` lists only home and scratch, so before this path a request for space on a project
(`--filesystem m5199`) was refused every time with exit 2. The quota commands are stubbed on PATH
with the output formats they print on Perlmutter.

Author: Jing Tao with Claude Code
"""
import os
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "check_resources.py"

MYQUOTA = """FILESYSTEM  SPACE_USED  SPACE_QUOTA  SPACE_PCT  INODE_USED  INODE_QUOTA  INODE_PCT
      home    38.42GiB     40.00GiB      96.0%     640.47K        1.00M      64.0%
  pscratch    45.70GiB     20.00TiB       0.2%       1.12M       10.00M      11.2%
"""
IRIS = """Project      Charged(user)    Allocated(user)     Charged    Allocated
---------  ---------------  -----------------  ----------  -----------
m5199              70147.5            48199.4     27656.7      48199.4
"""
PRJ_HEAD = """                  ---------- Space (GB) ---------     ------------- Inode --------------
Project             Usage      Quota    Percent          Usage       Quota     Percent
---------------   ---------  ---------  ---------     ----------  ----------  ----------
"""


def _stub(bindir, name, stdout):
    p = bindir / name
    p.write_text("#!/bin/sh\ncat <<'EOF'\n%sEOF\n" % stdout if stdout else "#!/bin/sh\nexit 0\n")
    p.chmod(0o755)


def _run(tmp_path, prj_rows, *args):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    _stub(bindir, "myquota", MYQUOTA)
    _stub(bindir, "iris", IRIS)
    _stub(bindir, "prjquota", (PRJ_HEAD + prj_rows) if prj_rows else "")
    env = dict(os.environ, PATH="%s:/usr/bin:/bin" % bindir)
    return subprocess.run([sys.executable, str(TOOL), *args], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, universal_newlines=True, env=env)


ROW = "m5199                 15203      20480         74        6817658    10000000          68\n"


def test_project_with_room_is_approved(tmp_path):
    p = _run(tmp_path, ROW, "--need-gb", "2", "--filesystem", "m5199")
    assert p.returncode == 0, p.stdout
    assert "OK: need 2.00 GiB on m5199, 5277.00 GiB free" in p.stdout


def test_project_without_room_is_refused(tmp_path):
    p = _run(tmp_path, ROW, "--need-gb", "6000", "--filesystem", "m5199")
    assert p.returncode == 1, p.stdout
    assert "INSUFFICIENT" in p.stdout and "short by 723.00 GiB" in p.stdout


def test_project_with_no_inodes_left_is_refused(tmp_path):
    full = "m5199                 15203      20480         74       10000000    10000000         100\n"
    p = _run(tmp_path, full, "--need-gb", "2", "--filesystem", "m5199")
    assert p.returncode == 1, p.stdout
    assert "inode quota is used up" in p.stdout


def test_unknown_project_fails_closed(tmp_path):
    # prjquota prints nothing on stdout for an unknown project and exits 0
    p = _run(tmp_path, "", "--need-gb", "2", "--filesystem", "nosuchproj")
    assert p.returncode == 2, p.stdout
    assert "REFUSING" in p.stdout and "prjquota has no project of that name [empty]" in p.stdout


def test_home_still_read_from_myquota(tmp_path):
    p = _run(tmp_path, ROW, "--need-gb", "1", "--filesystem", "home")
    assert p.returncode == 0, p.stdout
    assert "OK: need 1.00 GiB on home, 1.58 GiB free" in p.stdout
    assert "prjquota" not in p.stdout

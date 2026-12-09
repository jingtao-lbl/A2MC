"""`tools/ecosim_param_source_map.py` must read a source file that is not valid UTF-8.

visibility: public

ecosys `f77src/ecosys_core/stomate.f` (commit 8e15619) carries a Windows-1252 apostrophe, byte 0x92, in a
comment ("Richardson's number"). `Source._git` decoded `git show` output as strict UTF-8, so `Source.lines()`
raised `UnicodeDecodeError` and `tools/graph_gaps.py check`, whose source gate reads every cited file
through it, crashed on any gap citing stomate.f. A byte that cannot be decoded is replaced; the line count and
every other line are unchanged.

The repository is built under the case-independent `tmp/` of this checkout, never the system temp directory.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.ecosim_param_source_map import Source  # noqa: E402

TEXT = (b"      SUBROUTINE stomate(I,J)\r\n"
        b"C     RI=Richardson\x92s number\r\n"
        b"      VCGRO=VCMX*TFN1*VCDN\r\n"
        b"      END\r\n")


def _repo():
    d = ROOT / "tmp" / f"test_non_utf8_{uuid.uuid4().hex[:8]}"
    d.mkdir(parents=True)
    (d / "stomate.f").write_bytes(TEXT)
    for args in (["init", "-q"], ["add", "stomate.f"],
                 ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-C", str(d), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return d


def test_a_file_with_a_cp1252_byte_is_read_line_by_line():
    d = _repo()
    try:
        lines = Source(str(d), "HEAD").lines("stomate.f")
        assert len(lines) == 4
        assert lines[2].strip() == "VCGRO=VCMX*TFN1*VCDN"
        assert lines[1].startswith("C     RI=Richardson")
    finally:
        shutil.rmtree(d)

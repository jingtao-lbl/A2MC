"""`tools/ecosim_param_source_map.py` must resolve a line inside a TYPED function to that function.

visibility: public

`integer function RootAcctLayerEnd()` (EcoSIM `PlantBalMod.F90`, commit 9136415c) was read as module
scope because the routine-header pattern took no type prefix, so a citation naming the function
failed `tools/check_ecosim_seed_citations.py` E2. The model spec's `routine_decl_patterns` already
list the typed form. Account: `memory/dev_logs_adapterkit/20261020i_The_EcoSIM_Knowledge_Base_Describes_The_Layer_NK_Fix.md`.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.ecosim_param_source_map import enclosing_routine  # noqa: E402

SRC = """module PlantBalMod
  implicit none
contains
  subroutine SumRootBiome(NZ)
  integer :: NZ
  end subroutine SumRootBiome

  integer function RootAcctLayerEnd()
  implicit none
  RootAcctLayerEnd = 1
  end function RootAcctLayerEnd

  real(r8) function Scaled(x)
  real(r8) :: x
  Scaled = 2*x
  end function Scaled
end module PlantBalMod
""".splitlines()


def test_a_line_in_a_plain_subroutine_resolves():
    """The positive control."""
    assert enclosing_routine(SRC, 5) == "SumRootBiome"


def test_a_line_in_an_integer_function_resolves():
    assert enclosing_routine(SRC, 10) == "RootAcctLayerEnd"


def test_a_line_in_a_kind_typed_function_resolves():
    assert enclosing_routine(SRC, 15) == "Scaled"


def test_a_line_between_routines_is_module_scope():
    assert enclosing_routine(SRC, 7) == "<module scope>"

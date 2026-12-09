"""Tests for the DVM-DOS-TEM backend's target selection: one plant type, a list of them, a compartment.

visibility: public

`select_group_series` turns one extracted variable into the (time,) series a target scores. A
target names one plant type (`pft`), a list summed (`pfts`), or neither (all summed), and for a
variable written by compartment one of leaf, stem and root. The array here is built so that every
selection has one right answer, and each wrong selection (a list with a slot out of range, a
repeated slot, both keys at once) must raise rather than score something else.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_dvmdostem_target_selection.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
importlib.import_module("models.dvmdostem")
from models import registry  # noqa: E402


@pytest.fixture()
def be():
    b = registry.get_model("dvmdostem")
    b._dims["VEGC"] = ["time", "pftpart", "pft"]
    return b


def _vegc():
    """(time 2, compartment 3, plant type 10): value = 1000*time + 100*compartment + plant-type index."""
    t, c, p = np.meshgrid(np.arange(2), np.arange(3), np.arange(10), indexing="ij")
    return (1000.0 * t + 100.0 * c + p).astype(float)


def test_one_plant_type_and_one_compartment(be):
    s = be.select_group_series(_vegc(), {"variable": "VEGC", "pft": 3, "compartment": "root"})
    assert s.tolist() == [202.0, 1202.0]


def test_a_list_of_plant_types_is_summed_and_nothing_else(be):
    s = be.select_group_series(_vegc(), {"variable": "VEGC", "pfts": [1, 2], "compartment": "leaf"})
    assert s.tolist() == [0.0 + 1.0, 2000.0 + 1.0]


def test_a_list_with_every_compartment_sums_the_three(be):
    s = be.select_group_series(_vegc(), {"variable": "VEGC", "pfts": [6]})
    assert s.tolist() == [5.0 + 105.0 + 205.0, 3000.0 + 315.0]


def test_no_plant_type_sums_all_ten(be):
    s = be.select_group_series(_vegc(), {"variable": "VEGC", "compartment": "stem"})
    assert s.tolist() == [1000.0 + 45.0, 11000.0 + 45.0]


@pytest.mark.parametrize("target,err", [
    ({"pfts": [0, 1]}, IndexError),
    ({"pfts": [11]}, IndexError),
    ({"pfts": [2, 2]}, IndexError),
    ({"pfts": []}, IndexError),
    ({"pfts": [1], "pft": 2}, KeyError),
])
def test_a_list_that_cannot_be_meant_is_refused(be, target, err):
    with pytest.raises(err):
        be.select_group_series(_vegc(), dict(target, variable="VEGC", compartment="leaf"))


def test_pfts_is_a_field_screening_passes_to_the_backend(be):
    assert "pfts" in be.TARGET_FIELDS

"""tools/screen_model_ensemble.py: rank an ensemble from the Y matrix with every choice taken from the targets file.

visibility: public

Each test builds a small targets file and Y matrix and names the mistake it catches. The first is
the positive control: a ranking whose order is known by construction, so a tool that sorts the wrong
way, ranks the base case or scores a failed case fails it.
"""
import csv
import json
import math

import pytest
import yaml

from tools.screen_model_ensemble import main

OBS = {"A": 100.0, "B": 10.0}


def _targets(tmp_path, targets=None, cost_config=None):
    t = targets if targets is not None else {
        "A": {"variable": "a", "observed": OBS["A"], "uncertainty": 0.2},
        "B": {"variable": "b", "observed": OBS["B"], "uncertainty": 0.5},
    }
    cc = cost_config if cost_config is not None else {"error_method": "relative_error",
                                                      "aggregation_method": "rmsre", "tolerance": 0.1}
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump({"site": "S", "model": "m", "targets": t, "cost_config": cc}))
    return p


def _y(tmp_path, rows, name="y.csv", columns=("A", "B")):
    p = tmp_path / name
    with open(p, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case", "status", *columns])
        for r in rows:
            w.writerow(r)
    return p


ROWS = [
    (0, "COMPLETED", 120, 10),          # the base: A +20 %, B 0 %
    (1, "COMPLETED", 100, 10),          # perfect
    (2, "COMPLETED", 150, 10),          # A +50 %
    (3, "COMPLETED", 105, 14),          # A +5 %, B +40 %
    (4, "RUNNING", "nan", "nan"),
    (5, "COMPLETED", "SCORE_ERROR:KeyError", 10),
    (6, "SCORE_ERROR:ValueError", "nan", "nan"),
]


def _run(tmp_path, *extra, rows=ROWS, targets=None):
    out = tmp_path / "out"
    main(["--y", str(_y(tmp_path, rows)), "--targets", str(targets or _targets(tmp_path)),
          "--out-dir", str(out), "--label", "t", "--no-figure", *extra])
    ranked = list(csv.DictReader(open(out / "t_ranked.csv")))
    return ranked, json.load(open(out / "t_summary.json"))


def test_ranks_completed_cases_by_cost_and_leaves_the_base_out(tmp_path):
    ranked, s = _run(tmp_path)
    assert [r["case"] for r in ranked] == ["1", "3", "2"]
    assert s["base"]["n_in_band"] == 2 and s["n_cases_beating_base_cost"] == 1      # base cost 0.141
    assert s["status_counts"] == {"COMPLETED": 5, "RUNNING": 1, "SCORE_ERROR:ValueError": 1}
    assert s["completed_but_unscored"] == {"SCORE_ERROR:KeyError": 1}


def test_cost_is_the_targets_files_aggregate(tmp_path):
    ranked, _ = _run(tmp_path)
    case3 = next(r for r in ranked if r["case"] == "3")
    assert math.isclose(float(case3["cost"]), math.sqrt((0.05 ** 2 + 0.4 ** 2) / 2), rel_tol=1e-9)


def test_band_from_each_targets_uncertainty_by_default(tmp_path):
    ranked, s = _run(tmp_path)
    case3 = next(r for r in ranked if r["case"] == "3")
    assert case3["in_band_A"] == "1" and case3["in_band_B"] == "1"      # 5 % <= 20 %, 40 % <= 50 %
    assert "uncertainty" in s["band_source"]


def test_band_from_cost_config_tolerance_when_asked(tmp_path):
    ranked, s = _run(tmp_path, "--band", "tolerance")
    case3 = next(r for r in ranked if r["case"] == "3")
    assert case3["in_band_A"] == "1" and case3["in_band_B"] == "0"      # 40 % > 10 %
    assert "tolerance" in s["band_source"]


def test_distance_ranking_differs_from_cost_ranking(tmp_path):
    rows = [(0, "COMPLETED", 100, 10), (1, "COMPLETED", 119, 10), (2, "COMPLETED", 100, 16)]
    _, s = _run(tmp_path, rows=rows)
    assert [e["case"] for e in s["best_by_cost"]] == [1, 2]
    assert [e["case"] for e in s["best_by_distance"]] == [1, 2] and s["best_by_distance"][0]["distance"] == 0


def test_a_guard_is_reported_and_not_scored(tmp_path):
    t = {"A": {"observed": 100.0, "uncertainty": 0.2},
         "B": {"observed": 10.0, "uncertainty": 0.5, "scored": False}}
    ranked, s = _run(tmp_path, targets=_targets(tmp_path, t))
    assert s["scored_targets"] == ["A"] and s["guards_not_aggregated"] == ["B"]
    assert "re_B" not in ranked[0]


def test_cost_exclude_keeps_a_target_banded_but_out_of_the_cost(tmp_path):
    ranked, s = _run(tmp_path, "--cost-exclude", "B")
    case3 = next(r for r in ranked if r["case"] == "3")
    assert math.isclose(float(case3["cost"]), 0.05, rel_tol=1e-9)
    assert case3["in_band_B"] == "1" and s["cost_excluded"] == ["B"]


def test_cost_exclude_of_an_unknown_target_stops(tmp_path):
    with pytest.raises(SystemExit, match="names no scored target"):
        _run(tmp_path, "--cost-exclude", "C")


def test_a_target_without_the_chosen_band_stops(tmp_path):
    t = {"A": {"observed": 100.0}, "B": {"observed": 10.0, "uncertainty": 0.5}}
    with pytest.raises(SystemExit, match="carry no `uncertainty`"):
        _run(tmp_path, targets=_targets(tmp_path, t))


def test_tolerance_band_without_a_tolerance_stops(tmp_path):
    cc = {"error_method": "relative_error", "aggregation_method": "rmsre"}
    with pytest.raises(SystemExit, match="no `tolerance`"):
        _run(tmp_path, "--band", "tolerance", targets=_targets(tmp_path, cost_config=cc))


def test_no_error_method_stops_rather_than_choosing_one(tmp_path):
    with pytest.raises(SystemExit, match="error_method"):
        _run(tmp_path, targets=_targets(tmp_path, cost_config={"aggregation_method": "rmsre"}))


@pytest.mark.parametrize("obs", ["X.X", 0.0])
def test_a_placeholder_or_zero_observation_stops(tmp_path, obs):
    t = {"A": {"observed": obs, "uncertainty": 0.2}, "B": {"observed": 10.0, "uncertainty": 0.5}}
    with pytest.raises(SystemExit, match="finite non-zero"):
        _run(tmp_path, targets=_targets(tmp_path, t))


def test_a_case_in_two_matrices_with_different_values_stops(tmp_path):
    a = _y(tmp_path, [(1, "COMPLETED", 100, 10)], name="a.csv")
    b = _y(tmp_path, [(1, "COMPLETED", 101, 10)], name="b.csv")
    with pytest.raises(SystemExit, match="appears in two Y matrices"):
        main(["--y", str(a), "--y", str(b), "--targets", str(_targets(tmp_path)),
              "--out-dir", str(tmp_path / "o"), "--no-figure"])


def test_require_marks_viability_without_dropping_cases(tmp_path):
    ranked, s = _run(tmp_path, "--require", "A<=110")
    assert {r["case"]: r["viable"] for r in ranked} == {"1": "1", "3": "1", "2": "0"}
    assert s["n_viable"] == 2


def test_top_n_lists_are_one_case_per_line(tmp_path):
    _run(tmp_path, "--top-n", "2")
    assert (tmp_path / "out" / "t_top2_by_cost.txt").read_text() == "1\n3\n"


# ---- where the leading cases sit inside the parameter bounds (--design with --problem) ----

DESIGN_ROWS = [            # case N is row N-1; bounds p: [0, 10], q: [1, 3]
    (0.0, 2.0),            # case 1, perfect: p at the lower bound, q in the middle
    (5.0, 3.0),            # case 2, A +50 %: q at the upper bound
    (1.0, 1.0),            # case 3, A +5 % B +40 %: p near the lower bound, q at the lower bound
    (10.0, 2.0),           # case 4 (RUNNING in ROWS, never chosen)
    (0.0, 2.0), (0.0, 2.0),
]


def _design(tmp_path, rows=DESIGN_ROWS, names=("p", "q"), bounds=((0, 10), (1, 3))):
    d = tmp_path / "design.txt"
    d.write_text("".join(" ".join(str(v) for v in r) + "\n" for r in rows))
    p = tmp_path / "problem.json"
    p.write_text(json.dumps({"num_vars": len(names), "names": list(names), "bounds": [list(b) for b in bounds]}))
    return d, p


def _positions(tmp_path, *extra):
    d, p = _design(tmp_path)
    _run(tmp_path, "--design", str(d), "--problem", str(p), *extra)
    rows = {r["parameter"]: r for r in csv.DictReader(open(tmp_path / "out" / "t_parameter_positions.csv"))}
    return rows, json.load(open(tmp_path / "out" / "t_summary.json"))["parameter_positions"]


def test_positions_are_the_design_values_scaled_into_the_bounds(tmp_path):
    rows, pp = _positions(tmp_path)
    assert pp["cases"] == [1, 3, 2]                                       # the lowest-cost cases, best first
    assert [float(rows["p"][f"case{c}"]) for c in (1, 3, 2)] == [0.0, 0.1, 0.5]
    assert [float(rows["q"][f"case{c}"]) for c in (1, 3, 2)] == [0.5, 0.0, 1.0]


def test_a_parameter_most_cases_hold_near_one_bound_is_an_edge(tmp_path):
    rows, pp = _positions(tmp_path)
    assert rows["p"]["edge"] == "lower" and rows["q"]["edge"] == ""        # p: 2 of 3 within 0.1; q: 1 and 1
    assert [e["parameter"] for e in pp["edge_parameters"]] == ["p"]


def test_edge_share_and_margin_are_the_callers_choice(tmp_path):
    rows, _ = _positions(tmp_path, "--edge-share", "0.9")
    assert rows["p"]["edge"] == ""                                         # 2 of 3 is below 0.9
    rows, _ = _positions(tmp_path, "--edge-margin", "0.05", "--edge-share", "0.6")
    assert rows["p"]["edge"] == ""                                         # 0.1 is outside a 0.05 margin


def test_positions_top_limits_the_cases(tmp_path):
    _, pp = _positions(tmp_path, "--positions-top", "2")
    assert pp["cases"] == [1, 3]


def test_with_block_size_the_cases_are_the_best_of_each_block(tmp_path):
    _, pp = _positions(tmp_path, "--block-size", "2")                      # blocks {1, 2} and {3, 4}
    assert pp["cases"] == [1, 3] and "2 design blocks" in pp["selection"]


def test_design_without_problem_stops(tmp_path):
    d, _ = _design(tmp_path)
    with pytest.raises(SystemExit, match="go together"):
        _run(tmp_path, "--design", str(d))


def test_a_design_and_problem_that_disagree_stop(tmp_path):
    d, p = _design(tmp_path, names=("p", "q", "r"), bounds=((0, 10), (1, 3), (0, 1)))
    with pytest.raises(SystemExit, match="not the same design"):
        _run(tmp_path, "--design", str(d), "--problem", str(p))


def test_a_case_with_no_design_row_stops(tmp_path):
    d, p = _design(tmp_path, rows=DESIGN_ROWS[:2])                          # case 3 has no row
    with pytest.raises(SystemExit, match="no row in the design matrix"):
        _run(tmp_path, "--design", str(d), "--problem", str(p))


def test_no_design_means_no_positions(tmp_path):
    _, s = _run(tmp_path)
    assert s["parameter_positions"] is None and not (tmp_path / "out" / "t_parameter_positions.csv").exists()

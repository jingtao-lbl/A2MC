"""A round's housekeeping must not close over accepted knowledge-graph gaps that are still unbuilt.

visibility: public

`tools/check_workflow_state_offline.py::_check_graph_gaps_built` (round-housekeeping step 5b) warns
when a round's housekeeping is recorded while its model's gap file holds accepted entries, promoted
on or before that day, with no `in_graph` stamp. Each test builds a scratch repository root under
pytest's basetemp and passes it in, so no real case or model file is read.

Author: Jing Tao with Claude on Perlmutter.
"""
import importlib.util
import json
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("_cwso", str(REPO / "tools" / "check_workflow_state_offline.py"))
cwso = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cwso)
_spec = importlib.util.spec_from_file_location("_wso", str(REPO / "tools" / "workflow_state_offline.py"))
wso = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(wso)


def setup(tmp_path, entries, housekeeping):
    root = tmp_path / "repo"
    case = root / "use_cases" / "Mod_Site"
    (case / "config").mkdir(parents=True)
    (case / "memory").mkdir()
    (case / "config" / "mod_site_config.sh").write_text('export A2MC_MODEL="mod"\n')
    (root / "models" / "mod").mkdir(parents=True)
    (root / "models" / "mod" / "graph_gap_candidates.yaml").write_text(
        yaml.safe_dump({"schema": 1, "model": "mod", "candidates": entries}))
    d = {"calibration_round": 2, "housekeeping": housekeeping}
    path = case / "memory" / "workflow_state_offline_r02.json"
    path.write_text(json.dumps(d))
    return root, path, d


def gap(i, **kw):
    e = {"id": "mod-%03d" % i, "review": "accepted", "promoted_at": "2026-10-20"}
    e.update(kw)
    return e


HK = {"done_at": "2026-10-21", "kb_curated": True}


def test_an_unbuilt_gap_promoted_before_the_housekeeping_warns(tmp_path):
    root, path, d = setup(tmp_path, [gap(1), gap(2)], HK)
    w = cwso._check_graph_gaps_built(path, d, root=root)
    assert len(w) == 1 and "Mod_Site round 2" in w[0] and "2 accepted" in w[0] and "step 5b" in w[0]


def test_a_gap_already_in_the_graph_does_not_warn(tmp_path):
    root, path, d = setup(tmp_path, [gap(1, in_graph="2026-10-22")], HK)
    assert cwso._check_graph_gaps_built(path, d, root=root) == []


def test_a_gap_promoted_after_the_housekeeping_waits_for_the_next_round(tmp_path):
    root, path, d = setup(tmp_path, [gap(1, promoted_at="2026-11-20")], HK)
    assert cwso._check_graph_gaps_built(path, d, root=root) == []


def test_a_rejected_gap_does_not_warn(tmp_path):
    root, path, d = setup(tmp_path, [gap(1, review="rejected")], HK)
    assert cwso._check_graph_gaps_built(path, d, root=root) == []


def test_no_housekeeping_means_no_check(tmp_path):
    root, path, d = setup(tmp_path, [gap(1)], None)
    assert cwso._check_graph_gaps_built(path, d, root=root) == []


def test_a_model_with_no_gap_file_is_not_checked(tmp_path):
    root, path, d = setup(tmp_path, [gap(1)], HK)
    (root / "models" / "mod" / "graph_gap_candidates.yaml").unlink()
    assert cwso._check_graph_gaps_built(path, d, root=root) == []


def test_built_recorded_while_unstamped_entries_remain_asks_for_the_mark(tmp_path):
    root, path, d = setup(tmp_path, [gap(1)], dict(HK, graph_gaps_built=True))
    w = cwso._check_graph_gaps_built(path, d, root=root)
    assert len(w) == 1 and "--mark" in w[0]


def test_check_one_runs_the_graph_gap_check(tmp_path, monkeypatch):
    root, path, d = setup(tmp_path, [], HK)
    monkeypatch.setattr(cwso, "_check_graph_gaps_built", lambda p, dd: ["SENTINEL graph gaps"])
    _errors, warnings = cwso.check_one(str(path))
    assert "SENTINEL graph gaps" in warnings


def test_set_housekeeping_records_whether_the_gaps_were_built(tmp_path):
    (tmp_path / "memory").mkdir()
    st = wso.WorkflowStateOffline.load(calibration_round=1, site_dir=str(tmp_path))
    st.set_housekeeping(kb_curated=True)
    assert st.data["housekeeping"]["graph_gaps_built"] is None
    st.set_housekeeping(kb_curated=True, graph_gaps_built=True)
    assert st.data["housekeeping"]["graph_gaps_built"] is True
    st.set_housekeeping(kb_curated=True, graph_gaps_built=0)
    assert st.data["housekeeping"]["graph_gaps_built"] is False

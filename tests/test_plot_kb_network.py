"""`tools/plot_kb_network.py` must draw what its legend says and put each gap's id where it can be read.

visibility: public

Run against the REAL registered EcoSIM profile with a gap file written here, so the drawn network has
long curved edges of every kind. Each test is a way the figure was once wrong
(`feedback_a_check_that_cannot_fail`): a mechanism's effect on an output was drawn in the colour the
legend reserves for a parameter's direct effect, and gap ids were placed at the straight-line midpoint
of a curved edge, which put one id on another edge's curve and hid a second one behind it.
Account: `memory/dev_logs_adapterkit/20261020d_The_Mechanism_Graph_Labelled_Its_Gaps_On_The_Wrong_Curves.md`.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import itertools
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "plot_kb_network.py"
PROFILE = "ecosim-cb243228"

pytestmark = pytest.mark.skipif(not (REPO / "rag" / "graphs" / f"{PROFILE}.json").is_file(),
                                reason="the EcoSIM graph is not in this tree")

# Six gaps of the shapes a cycle report stages: mechanism -> named output, mechanism -> other output,
# and parameter -> named output, several sharing an endpoint and spanning two or three columns.
GAPS = [("G1", "mechanism:Microbial_N_P_Mineralization_Immobilization", "output:Uptk_NMin_CumYr_FLX_pft"),
        ("G2", "parameter:VMXO", "output:ECO_GPP_col"),
        ("G3", "parameter:SPOSC", "output:ECO_GPP_col"),
        ("G4", "mechanism:SOM_Hydrolysis", "output:HUMUS_C_col"),
        ("G5", "mechanism:Microbial_Mortality_Recycling", "output:HUMUS_C_col"),
        ("G6", "mechanism:SOM_Hydrolysis", "output:tSoilOrgC_col")]


@pytest.fixture(scope="module")
def drawn(tmp_path_factory):
    d = tmp_path_factory.getbasetemp() / "kbplot"
    d.mkdir(exist_ok=True)
    gaps = d / "graph_gap_candidates.yaml"
    gaps.write_text(yaml.safe_dump(dict(
        schema=1, model="ecosim", profile=PROFILE, source_commit="0340d71b", new_nodes={},
        candidates=[{"id": i, "from": f, "relation": "affects", "to": t, "source": "f90src/X.F90:1",
                     "claim": "test", "prompted_by": "test", "found": "2026-10-20", "review": "pending"}
                    for i, f, t in GAPS]), sort_keys=False))
    r = subprocess.run([sys.executable, str(TOOL), "--model", "ecosim", "--profile", PROFILE,
                        "--params", "VCMX", "SPOSC", "SPOMC", "SLA1",
                        "--outputs", "ECO_GPP_col", "ECO_RA_col", "ECO_RH_col", "ECO_LAI_col", "HUMUS_C_col",
                        "tSoilOrgC_col", "--hops", "3", "--gaps", str(gaps), "--out", str(d / "fig")],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads((d / "fig.json").read_text())


LONG_CLAIM = ("A claim the length a cycle report writes: the route from the parameter through the routine that "
              "reads it to the variable the output reports, with the line of each step and the condition the edge "
              "holds under, so that the footer beneath the figure runs to many wrapped lines. ") * 5


@pytest.fixture(scope="module")
def drawn_long(tmp_path_factory):
    d = tmp_path_factory.getbasetemp() / "kbplot_long"
    d.mkdir(exist_ok=True)
    gaps = d / "graph_gap_candidates.yaml"
    gaps.write_text(yaml.safe_dump(dict(
        schema=1, model="ecosim", profile=PROFILE, source_commit="0340d71b", new_nodes={},
        candidates=[{"id": i, "from": f, "relation": "affects", "to": t, "source": "f90src/X.F90:1",
                     "claim": LONG_CLAIM, "prompted_by": "test", "found": "2026-11-21", "review": "pending"}
                    for i, f, t in GAPS]), sort_keys=False))
    r = subprocess.run([sys.executable, str(TOOL), "--model", "ecosim", "--profile", PROFILE,
                        "--params", "VCMX", "SPOSC", "SPOMC", "SLA1",
                        "--outputs", "ECO_GPP_col", "ECO_RA_col", "ECO_RH_col", "ECO_LAI_col", "HUMUS_C_col",
                        "tSoilOrgC_col", "--hops", "3", "--gaps", str(gaps), "--out", str(d / "fig")],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads((d / "fig.json").read_text())


def test_a_long_footer_stays_below_the_network(drawn_long):
    """The footer's height was estimated per wrapped line and the estimate ran short, so a long footer of gap
    claims grew up into the axes and printed over the lowest nodes."""
    lay = drawn_long["layout_px"]
    assert lay["footer_top_px"] is not None, "the positive control: this figure has a footer"
    assert lay["footer_estimate_short_in"] > 0, ("the positive control: the per-line estimate falls short for "
                                                 "this footer, which is the case the old layout drew over the nodes")
    assert lay["footer_top_px"] <= lay["axes_bottom_px"] + 1, lay
    assert lay["footer_top_px"] < lay["lowest_node_px"], lay


def test_only_a_parameters_effect_on_an_output_is_drawn_as_direct(drawn):
    """The legend reserves the 'direct' colour for parameter -> output with no mechanism named."""
    kinds = {n["id"]: n["type"] for n in drawn["nodes"]}
    direct = [e for e in drawn["edges"] if e["style"] == "direct"]
    assert direct, "the positive control: this network has direct parameter -> output edges"
    assert all(kinds[e["source"]] == "parameter" and kinds[e["target"]] == "output" for e in direct)
    mech_out = [e for e in drawn["edges"] if e["kind"] != "gap" and kinds[e["source"]] == "mechanism"
                and kinds[e["target"]] == "output"]
    assert mech_out, "the positive control: this network has stored mechanism -> output edges"
    assert all(e["style"] == "graph" for e in mech_out)


def _overlap(b, q):
    return b[0] < q[2] and q[0] < b[2] and b[1] < q[3] and q[1] < b[3]


def test_every_gap_id_is_drawn_and_no_two_share_a_spot(drawn):
    """An id at the chord midpoint of a curved edge can land on another id; one of the two is then hidden."""
    px = drawn["gap_label_px"]                      # display pixels at the figure's own dpi
    assert sorted(px) == sorted(g for g, _, _ in GAPS)
    for (a, ba), (b, bb) in itertools.combinations(drawn["gap_label_box_px"].items(), 2):
        assert not _overlap(ba, bb), f"{a} and {b} are drawn over each other"


DVM_PROFILE = "dvmdostem-a0d37bcb"


@pytest.mark.skipif(not (REPO / "rag" / "graphs" / f"{DVM_PROFILE}.json").is_file()
                    or not (REPO / "models" / "dvmdostem" / "graph_gap_candidates.yaml").is_file(),
                    reason="the DVM-DOS-TEM graph or gap registry is not in this tree")
def test_ids_whose_curves_meet_are_pulled_apart(tmp_path):
    """The collision test once compared label CENTRES within 22 by 14 pixels, while an id is about 70 pixels
    wide, so two ids side by side passed it and one hid the other (dvmdostem-011 behind dvmdostem-012 in a
    cycle report's mechanism graph). Redraw that network and require the measured boxes apart."""
    r = subprocess.run([sys.executable, str(TOOL), "--model", "dvmdostem", "--profile", DVM_PROFILE,
                        "--params", "nmax", "cfall(0)", "cfall(2)", "cmax", "kdcrawc",
                        "--outputs", "NPP", "INGPP", "INNPP", "VEGC", "VEGNSTR", "AVLN", "NETNMIN",
                        "--gaps", str(REPO / "models" / "dvmdostem" / "graph_gap_candidates.yaml"),
                        "--out", str(tmp_path / "fig")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    d = json.loads((tmp_path / "fig.json").read_text())
    mids = d["gap_label_mid_box_px"]
    clash = [(a, b) for a, b in itertools.combinations(mids, 2) if _overlap(mids[a], mids[b])]
    assert clash, "the positive control: two ids collide at their curve midpoints, so one must be moved"
    # the old test moved an id only until the centres were 22 pixels apart; an id wider than twice that still
    # overlaps its neighbour there, which is how one hid the other
    assert min(b[2] - b[0] for b in mids.values()) > 2 * 22, "the positive control: an id is wider than 44 px"
    for (a, ba), (b, bb) in itertools.combinations(d["gap_label_box_px"].items(), 2):
        assert not _overlap(ba, bb), f"{a} and {b} are drawn over each other"


def test_a_curve_spanning_columns_runs_through_no_node_box(tmp_path):
    """An edge crossing more than one column had its bend fixed by the span alone, so where a node box sat on its
    path the line ran under the box and seemed to enter that node and leave it, reading as a route through a
    mechanism the edge does not name (EcoSIM_Kougarok R1 c03's mechanism graph drew CNLF's direct effect on
    LEAF_C_pft through Plant_Autotrophic_Respiration). Redraw that network: the default bend must cross a box
    there, and the drawn one must cross none."""
    gaps = tmp_path / "graph_gap_candidates.yaml"
    cands = [("G1", "parameter:CPLF", "controls", "mechanism:Plant_Autotrophic_Respiration"),
             ("G2", "parameter:CPLF", "controls", "mechanism:Leaf_Area_Expansion"),
             ("G3", "parameter:CNLF", "controls", "mechanism:Plant_Autotrophic_Respiration"),
             ("G4", "mechanism:Plant_Autotrophic_Respiration", "affects", "output:SHOOT_NONSTC_pft")]
    gaps.write_text(yaml.safe_dump(dict(
        schema=1, model="ecosim", profile=PROFILE, source_commit="32f5f8c9", new_nodes={},
        candidates=[{"id": i, "from": f, "relation": r, "to": t, "source": "f90src/X.F90:1", "claim": "test",
                     "prompted_by": "test", "found": "2026-11-27", "review": "accepted"} for i, f, r, t in cands]),
        sort_keys=False))
    r = subprocess.run([sys.executable, str(TOOL), "--model", "ecosim", "--profile", PROFILE,
                        "--params", "CNLF", "CPLF",
                        "--mechanisms", "Leaf_Protein_Colimitation", "Plant_Autotrophic_Respiration", "Leaf_Area_Expansion",
                        "--outputs", "LEAF_C_pft", "Root_C_pft", "SHOOT_NONSTC_pft",
                        "--gaps", str(gaps), "--out", str(tmp_path / "fig")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    d = json.loads((tmp_path / "fig.json").read_text())
    assert any(e["default_crosses_boxes"] for e in d["edges"]), \
        "the positive control: the span-only bend runs through a node box on this network"
    crossing = [(e["source"], e["target"], e["crosses_boxes"]) for e in d["edges"] if e["crosses_boxes"]]
    assert not crossing, crossing


def test_a_rejected_gap_is_not_drawn(tmp_path):
    """The legend calls a drawn gap 'confirmed in model source'. A candidate reviewed `rejected` had its edge found
    false (EcoSIM_Kougarok R1 c00's G2, whose cited lines send the meltwater to the litter, not the snowpack), so
    drawing it would put a false claim on the figure. One accepted and one rejected candidate on the same network:
    the accepted one is drawn, the rejected one is not."""
    gaps = tmp_path / "graph_gap_candidates.yaml"
    gaps.write_text(yaml.safe_dump(dict(
        schema=1, model="ecosim", profile=PROFILE, source_commit="0340d71b", new_nodes={},
        candidates=[{"id": i, "from": f, "relation": "affects", "to": t, "source": "f90src/X.F90:1", "claim": "test",
                     "prompted_by": "test", "found": "2026-11-26", "review": rv}
                    for (i, f, t), rv in zip(GAPS[:2], ("accepted", "rejected"))]), sort_keys=False))
    r = subprocess.run([sys.executable, str(TOOL), "--model", "ecosim", "--profile", PROFILE,
                        "--params", "VCMX", "SPOSC", "--outputs", "ECO_GPP_col", "Uptk_NMin_CumYr_FLX_pft",
                        "--hops", "3", "--gaps", str(gaps), "--out", str(tmp_path / "fig")],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    d = json.loads((tmp_path / "fig.json").read_text())
    drawn_ids = {e["gap_id"] for e in d["edges"] if e["kind"] == "gap"}
    assert "G1" in drawn_ids, "the positive control: the accepted candidate is drawn"
    assert "G2" not in drawn_ids


def test_a_coupling_gap_is_drawn_as_a_gap(tmp_path):
    """A depends_on edge was always drawn grey and dotted, the style the legend reserves for a coupling the graph
    HOLDS, so a staged coupling the graph lacks looked identical to a stored one and carried no id (EcoSIM_Kougarok
    R1 c04's mechanism graph, whose two gaps couple CHL to CNLF and CPLF). The stored coupling keeps its style; the
    staged one is a gap, with its id on its curve."""
    gaps = tmp_path / "graph_gap_candidates.yaml"
    gaps.write_text(yaml.safe_dump(dict(
        schema=1, model="ecosim", profile=PROFILE, source_commit="32f5f8c9", new_nodes={},
        candidates=[{"id": "G1", "from": "parameter:CHL", "relation": "depends_on", "to": "parameter:CNLF",
                     "source": "f90src/X.F90:1", "claim": "test", "prompted_by": "test", "found": "2026-11-27",
                     "review": "accepted"}]), sort_keys=False))
    r = subprocess.run([sys.executable, str(TOOL), "--model", "ecosim", "--profile", PROFILE,
                        "--params", "CNLF", "CPLF", "CHL", "--outputs", "LEAF_C_pft", "CAN_GPP_pft",
                        "--gaps", str(gaps), "--out", str(tmp_path / "fig")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    d = json.loads((tmp_path / "fig.json").read_text())
    stored = [e for e in d["edges"] if e["relation"] == "depends_on" and e["kind"] == "stored"]
    assert stored and all(e["style"] == "coupling" for e in stored), \
        "the positive control: CNLF and CPLF are coupled in the graph, drawn as a coupling"
    staged = [e for e in d["edges"] if e["relation"] == "depends_on" and e["kind"] == "gap"]
    assert [e["gap_id"] for e in staged] == ["G1"]
    assert staged[0]["style"] == "gap"
    assert "G1" in d["gap_label_px"], "a staged coupling carries its id on the figure"


@pytest.mark.skipif(not (REPO / "rag" / "graphs" / f"{DVM_PROFILE}.json").is_file()
                    or not (REPO / "models" / "dvmdostem" / "graph_gap_candidates.yaml").is_file(),
                    reason="the DVM-DOS-TEM graph or gap registry is not in this tree")
def test_rows_keep_their_height_when_long_curves_widen_the_limits(tmp_path):
    """Long curves made the tool widen the y-limits on an axes of fixed height, so each row got fewer pixels and
    the two-line mechanism boxes of one column overlapped their neighbours (DVM-DOS-TEM_Kougarok R1 cycle 1's
    mechanism graph: Foliage And Phenology hidden behind Carbon Allocation and Tissue CN And Nitrogen Limitation).
    The figure now grows so a row keeps its height: no two boxes of one column may overlap."""
    r = subprocess.run([sys.executable, str(TOOL), "--model", "dvmdostem", "--profile", DVM_PROFILE,
                        "--params", "static_lai[6]", "cmax", "cpartr", "--outputs", "VEGC", "GPP", "NPP", "INGPP", "AVLN",
                        "--gaps", str(REPO / "models" / "dvmdostem" / "graph_gap_candidates.yaml"),
                        "--out", str(tmp_path / "fig")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    d = json.loads((tmp_path / "fig.json").read_text())
    assert d["layout_px"]["row_growth"] > 1.5, ("the positive control: the curves of this network widen the limits "
                                                "enough that rows would have shrunk below a box's height")
    boxes, col = d["node_box_px"], d["node_column"]
    overlapping = [(p, q) for p, q in itertools.combinations(boxes, 2) if col[p] == col[q] and _overlap(boxes[p], boxes[q])]
    assert not overlapping, overlapping
    assert d["layout_px"]["footer_top_px"] <= d["layout_px"]["axes_bottom_px"] + 1, d["layout_px"]

"""tools/check_number_trace.py: every number a case log or report states comes from a file it cites.

visibility: public

Each test pairs a document that must pass with one that must fail, so none can pass by reaching
nothing. Documents are written into a temporary `use_cases/<Model>_<Case>/` tree; the git-held
filter is stubbed, since a temporary file is in no repository.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_number_trace as nt  # noqa: E402

DAY = nt.NUMBER_TRACE_SINCE


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setattr(nt, "_held_by_git", lambda p: True)
    nt._POOLS.clear()
    c = tmp_path / "use_cases" / "Model_Case"
    (c / "memory" / "logs").mkdir(parents=True)
    (c / "reports").mkdir()
    return c


def _log(case: Path, body: str, stem: str = f"{DAY}a_free_form_note") -> Path:
    folder = case / "memory" / "phase_results" / stem
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "result.txt").write_text("RH 0.8755 GPP 0.912 share 0.74 cases 512\n")
    p = case / "memory" / "logs" / f"{stem}.md"
    p.write_text(f"# A note\n\n**Date:** today\n\n---\n\n{body}\n")
    return p


def _flagged(doc: Path) -> list[str]:
    return [tok for _, tok, _ in nt.trace(doc)]


def test_a_number_a_cited_file_holds_is_traced_and_one_it_does_not_hold_is_flagged(case):
    ok = _log(case, "RH reached 0.876 and GPP 0.912 (`result.txt`).")
    assert _flagged(ok) == []
    bad = _log(case, "RH reached 0.883 (`result.txt`).", stem=f"{DAY}b_other")
    (case / "memory" / "phase_results" / f"{DAY}b_other" / "result.txt").write_text("RH 0.8755\n")
    assert _flagged(bad) == ["0.883"]


def test_a_comma_between_table_fields_is_not_a_thousands_separator(case):
    """A CSV row `51,4287` holds 51 and 4287, not 51428 and 7; a prose `1,234` is still 1234."""
    doc = _log(case, "Output 51 was at cycle 4287 of 1,234 (`dates.csv`, `notes.txt`).")
    folder = case / "memory" / "phase_results" / doc.stem
    (folder / "dates.csv").write_text("requested_date,output_index,cycle\n1998-03-09,51,4287\n")
    (folder / "notes.txt").write_text("1,234 cycles in all\n")
    assert _flagged(doc) == []
    (folder / "dates.csv").write_text("requested_date,output_index,cycle\n1998-03-09,51,4288\n")
    nt._POOLS.clear()
    assert _flagged(doc) == ["4287"]


def test_all_alone_names_no_scope_and_exits_2(capsys):
    assert nt.main(["--all"]) == 2
    assert "needs a scope" in capsys.readouterr().out


def test_a_block_with_no_citation_draws_on_its_sections_citations_and_not_on_other_sections(case):
    doc = _log(case, "## Results\n\nThe source is `result.txt`.\n\nGPP reached 0.912.\n\n"
                     "## Elsewhere\n\nSomething else reached 0.912 as well, and 0.444.")
    assert _flagged(doc) == ["0.444"]          # the second 0.912 is a restatement of a traced value


def test_rounding_and_percent_forms_match_at_the_precision_written(case):
    doc = _log(case, "RH 0.88 and 0.876, and 74% of cases (`result.txt`).")
    assert _flagged(doc) == []
    doc2 = _log(case, "75% of cases (`result.txt`).", stem=f"{DAY}c_pct")
    (case / "memory" / "phase_results" / f"{DAY}c_pct" / "result.txt").write_text("share 0.74\n")
    assert _flagged(doc2) == ["75%"]


def test_a_restated_number_passes_only_when_another_block_traces_it(case):
    doc = _log(case, "## Summary\n\nGPP was 0.912 and RH 0.501.\n\n## Detail\n\nGPP 0.912 (`result.txt`).")
    assert _flagged(doc) == ["0.501"]


def test_labels_dates_years_codes_and_designs_are_not_claims(case):
    doc = _log(case, "Figure 12 and Figures 13 to 15, §3.6, attempt 11, seed 2, in 2014 on 7 May and "
                     "2026-10-30, a 365-day window, version `v2.626`, step 4, cut `a2_seed12`.")
    assert _flagged(doc) == []


def test_a_file_too_large_to_trace_against_is_not_a_source(case, monkeypatch):
    monkeypatch.setattr(nt, "MAX_NUMBERS", 3)
    doc = _log(case, "RH reached 0.876 (`result.txt`).")
    assert _flagged(doc) == ["0.876"]


def test_a_file_git_ignores_is_not_a_source(case, monkeypatch):
    doc = _log(case, "RH reached 0.876 (`result.txt`).")
    monkeypatch.setattr(nt, "_held_by_git", lambda p: False)
    assert _flagged(doc) == ["0.876"]


def test_an_embedded_figure_brings_its_data_file(case):
    stem = f"{DAY}d_fig"
    folder = case / "memory" / "phase_results" / stem
    folder.mkdir(parents=True)
    (folder / "plot.png").write_bytes(b"\x89PNG")
    (folder / "plot.json").write_text('{"r2": 0.9431}')
    doc = _log(case, f"![](../phase_results/{stem}/plot.png)\n\n**Figure 1.** The skill reaches 0.943.",
               stem=stem)
    (folder / "result.txt").unlink()
    assert _flagged(doc) == []


def test_which_documents_are_judged(case, tmp_path):
    free = _log(case, "x")
    phase = case / "memory" / "logs" / f"{DAY}e_phase3_diagnosis_r01_x.md"
    phase.write_text("x")
    rep = case / "reports" / f"{DAY}a_Report" / "report.md"
    rep.parent.mkdir()
    rep.write_text("x")
    dev = tmp_path / "memory" / "dev_logs_adapterkit" / f"{DAY}a_Dev.md"
    dev.parent.mkdir(parents=True)
    dev.write_text("x")
    assert (nt.kind(free), nt.kind(phase), nt.kind(rep), nt.kind(dev)) == ("log", None, "report", None)
    old = _log(case, "x", stem="20200101a_old")
    assert nt.judged(free) and nt.judged(rep) and not nt.judged(old)


def test_the_command_exits_1_on_an_untraced_number_0_when_clean_and_2_on_a_missing_file(case, capsys):
    ok = _log(case, "RH 0.876 (`result.txt`).")
    assert nt.main([str(ok)]) == 0
    bad = _log(case, "RH 0.123 (`result.txt`).", stem=f"{DAY}f_bad")
    assert nt.main([str(bad)]) == 1
    assert nt.main([str(case / "nope.md")]) == 2


def test_a_code_block_before_a_claim_does_not_shift_which_paragraph_it_is_judged_in(case):
    """A multi-line code block (or comment) is dropped from the prose, and must leave its lines in
    place: collapsed to one, every later claim was judged against an earlier paragraph's citations."""
    body = ("Setup notes with no number and one citation (`other.txt`).\n\n"
            "```bash\nstep one\nstep two\nstep three\nstep four\n```\n\n"
            "<!-- a comment\nover two lines -->\n\n"
            "The run used 512 cases (`result.txt`).")
    ok = _log(case, body)
    (case / "memory" / "phase_results" / f"{DAY}a_free_form_note" / "other.txt").write_text("nothing 99\n")
    assert _flagged(ok) == []
    assert [line for line, _, _ in nt.trace(_log(case, body.replace("512", "513"), stem=f"{DAY}c_bad"))] == [19]

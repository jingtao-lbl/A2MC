# `reports/` — the project team-facing synthesis

**A report is written for the project team.** It carries the scientific reasoning and analysis for the calibration work, with verified artifacts and source links tracing back to `../memory/logs/` and `../memory/phase_results/`.

## Skills to use when working in this folder

| doing what | skill |
|---|---|
| **writing any report here** | **`write-report`** |
| every figure in it | **`plotting`** |
| a single round's close-out | **`summarize-calibration-round`** |
| comparing rounds R1…RN | **`compare-calibration-rounds`** |
| an investigation that is not a round close | **`scientific-analysis`**, or **`diagnose-forensics`** for an anomaly |
| sending it outside the repo | **`markdown-to-pdf`** |

## What belongs here, and what does not

| | goes to |
|---|---|
| the case's **model setup report**, required before its first ensemble design (`templates/reports/model_setup_report_template.md`, `onboard-case` Step 6) | **here** |
| a **cycle** report, a **round summary**, a cross-round synthesis, a standalone investigation | **here** |
| the per-phase reasoning chain | `memory/logs/` |
| figures, data, generating scripts | `memory/phase_results/{stem}/` |
| model source changes and which round ran which binary | `memory/model_evolution/` |

A report **cites** `phase_results/` and copies in only the rendered PNG, and each figure's `**Figure N.**` caption names the script that produced it. The canonical script stays with its figure in the phase folder; regenerate it there, never here. Each copied figure is mapped to its source in this report folder's `figure_sources.tsv`: `python3 tools/check_report_figure_freshness.py <report_dir> --init` writes the entries for byte-identical copies, and a figure the report drew itself is declared on a `# report-native <figure.png>` line. Pre-commit check 20 uses the map to refuse a copy that no longer matches its source, and check 46 uses it to find the script the caption must name; in a report folder dated 2026-09-15 or later an unmapped figure blocks the commit.

## The conventions that make a report readable cold

- **Executive summary first**, then finding → mechanism → evidence.
- **Figures over tables over words.** Every figure gets a caption and a bold `**Figure N.**` heading; alt text stays **empty** (`![](fig.png)`) because pandoc's `implicit_figures` turns alt text into a `<figcaption>`, so a labelled alt renders the label twice. Pre-commit check 16 (`tools/check_report_conformance.py`, rule R7) rejects one, and check 46 (`tools/check_report_figures.py`) rejects a caption that does not name its figure's script, or a copy of a phase figure's script in this folder.
- **Every quantitative claim names its source** — the figure, the statistic, or the data file.
- **Equations in LaTeX** (`$…$`), never ASCII art.
- **No em dashes** in reports specifically; logs use them freely.
- **Prose is not hard-wrapped.** One paragraph, one line.
- **Author line:** `**Author:** Jing Tao with A2MC`.

## Naming

`YYYYMMDDx_Topic/`, one folder per report, each self-contained: the `.md`, its figures, their captions, and the data. `YYYYMMDDx_Model_Setup_<Topic>/` holds the model setup report, which `tools/check_setup_report.py` finds by that name; `YYYYMMDDx_R*_c*/` closes an experiment cycle; `YYYYMMDDx_*_ROUND_SUMMARY/` closes a round and carries the next-round work plan.

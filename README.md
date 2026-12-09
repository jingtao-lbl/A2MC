# A2MC: Agentic Adaptive Multi-target Calibration

[![CAF Agent of the Week](https://img.shields.io/badge/CAF-Agent%20of%20the%20Week-blue)](https://github.com/AI-ModCon/BaseCAF_agent_of_the_week/blob/main/AotW-05-A2MC.md)

**Status:** Implementation Complete <br>
**Version:** 2.826 <br>
**Purpose:** Fully autonomous multi-target calibration of process-based environmental models using AI API + HPC + RAG/GraphRAG + Adaptive Memory. This repo is the **non-CIME line** (EcoSIM, PFLOTRAN, ATS, DVM-DOS-TEM, ecosys); for a CIME-configured Earth system model see **Which A2MC do you want?** below.

> **New here? Start with the [Getting Started tutorial](https://jingtao-lbl.github.io/A2MC/tutorial/A2MC_Getting_Started.html).** It takes you from a machine with nothing installed to a calibration case ready for its first round: installing and signing in to Claude Code, cloning, the Python environment, building your model, and creating your case with the agent. In a clone it is `docs/tutorial/A2MC_Getting_Started.html`, one self-contained page you can open directly in a browser. For the full operational detail afterwards — configuration reference, per-phase behavior, module APIs, knowledge-system internals, state persistence, cost, and reporting — see the [**A2MC User Guide**](docs/a2mc_reference/user_guide.md).

---

## Which A2MC do you want?

A2MC ships as **two public repositories**, split by **how your model is built and run**. Pick by that, not by which sounds newer.

| | [**A2MC-elm**](https://github.com/jingtao-lbl/A2MC-elm) | [**A2MC**](https://github.com/jingtao-lbl/A2MC) (this repo) |
|---|---|---|
| **use it for** | **CIME-configured Earth system models** | **models that are not CIME-configured** |
| models today | ELM, ELM-FATES | EcoSIM, PFLOTRAN, ATS, DVM-DOS-TEM, ecosys |
| how a case is built and run | CIME | each model's own backend under `models/<name>/` |
| machine config to source | `a2mc_config.sh` | `a2mc_noncime_config.sh` |
| adding a model | the built-in FATES path | the `models/` registry + the `onboard-model` workflow |
| worked reference case (**developed against**, to be shipped) | `ELM-FATES_Kougarok` | `EcoSIM_Kougarok` |

**If your model runs under CIME, use A2MC-elm.** That is where the CIME workflow, the FATES adapter and the Kougarok reference case are developed and shipped, and where that work is strongest.

**If it does not, use this repo.** The adapter layer here exists precisely for models with their own build and run path: describe the model once as a `ModelSpec` plus a backend, and the 7-phase workflow, the knowledge system and the agent skills all apply unchanged.

**This repo also contains the FATES code path**, so it is a superset of A2MC-elm's framework by content. It ships **no case study** — the `use_cases/` surface here is `TEMPLATE/` plus one `*_template` demo case per onboarded model, which is what you copy to start your own. The Kougarok case itself lives in A2MC-elm. The split is about where each line's *development* happens, not about which code is present.

**They converge later.** A2MC is intended to serve both, and **A2MC-elm will fold into A2MC**. Until then the two are developed independently so neither waits on the other.

---

## Motivation

Earth system models like ELM-FATES contain hundreds of parameters that must be calibrated against observations at each study site. Traditional calibration is a months-long manual process of running ensembles on HPC, inspecting sensitivity analyses, and making expert decisions about which parameters to adjust. Black-box optimizers (genetic algorithms, gradient descent) work well when the parameter space already contains viable solutions, but for novel model configurations where no prior successful calibration exists (e.g., ELM-FATES CNP at Arctic sites), the initial ensemble may entirely miss observational ranges. In these cases, numerical optimization alone cannot identify the mechanistic barriers preventing calibration. A2MC addresses this by combining optimization with interpretable, hypothesis-driven reasoning that diagnoses *why* the model fails and proposes targeted fixes.

A2MC replaces the manual process with an autonomous, interpretable workflow that:

- **Leverages a model-specific knowledge base** through hybrid RAG/GraphRAG retrieval over documentation, codebase wikis, and curated parameter-mechanism-output relationships
- **Diagnoses root causes** of calibration failures using LLM reasoning augmented with retrieved knowledge
- **Generates and tests hypotheses** with specific parameter modifications and predicted outcomes
- **Satisfies multiple targets simultaneously** (biomass, fluxes, phenology across PFTs), reducing equifinality through mechanistically defensible solutions
- **Learns across sessions** via persistent adaptive memory, avoiding repeated failures across sites and campaigns
- **Minimizes HPC cost** by selecting among flexible iteration paths (re-diagnose, skip testing, redesign, converge)

<p align="center">
  <img src="plot/A2MC_Workflow_Horizontal_Finalized_General.png" width="100%" alt="A2MC 7-phase calibration workflow for process-based models">
</p>

<p align="center"><sub>The <b>AI</b> badges mark where the <b>online</b> loop calls the AI API. Offline, every phase is agent-driven.</sub></p>

---

## Two Ways to Run A2MC

A2MC is **one agent you run two ways**. The intelligence lives in the repo's shared assets — operating rules, a skills catalog, persistent memory, episodic logs, RAG knowledge, and tools — and two different runtimes consume those same assets:

| | **Autonomous agent** (online) | **Interactive agent** (offline) |
|---|---|---|
| Runtime | `python orchestrator.py --run` — AI API inside a Python state machine | A coding-agent harness (e.g. Claude Code) operating directly in the repo |
| Driver | Fixed Phase 0→7 state machine | Human conversation, turn-by-turn |
| Cadence | Unattended, at scale (`--run` checkpoints by default; `--no-review` = fully autonomous) | Human-in-the-loop |
| Best for | The repetitive, well-defined calibration loop | Open-ended, exploratory, one-off, judgment-heavy tasks |
| Curated memory | **Proposes** (auto-learned lessons staged for review) | **Promotes** (the sole writer of curated knowledge) |

A2MC is **model-aware**: the same repo calibrates several models, and each has its own adapter, run scripts and knowledge base. Both runtimes establish the active model, its checkout and the knowledge-base profile that matches it (`python tools/describe_mode.py`, after sourcing the case's site config) and adapt, and both read and write the **same knowledge substrate**, so discoveries made by one agent compound in the other.

- **Online agent:** the Quick Start below. `python orchestrator.py --run` drives the full Phase 0→7 loop.
- **Offline agent:** any coding-agent harness opened in a clone of this repo. Its operating contract is [`AGENTS.md`](AGENTS.md) (harness-neutral); on startup the harness auto-loads the operating rules plus the capability catalog of skills in `.claude/skills/` (indexed in [`docs/a2mc_reference/skills_catalog.md`](docs/a2mc_reference/skills_catalog.md)). Once a case is calibrating, the agent is driven by the same Phase 0→7 loop, held as state on disk and advanced by the calibration skills, with optional human-in-the-loop guidance; outside the loop you drive it by conversation. It is also the tool for work the fixed loop cannot do (forensics, synthesis, triage, one-off analysis) and, because of the curated-memory gate, the **only** writer of vetted knowledge.

**The knowledge loop** — the two agents are two writers on one knowledge substrate, so improvements compound across both:

```
  Interactive agent  ──writes/promotes──►  calibration logs / curated knowledge / tools
        ▲                                          │
        │ reasons over                             │ absorbed by
        │ phase logs + run state                   ▼
  Autonomous agent  ◄──reads / PROPOSES──  MemoryManager (propose mode) + RAG + phase logs
```

A discovery vetted by either agent is available to the other on the next run.

---

## Architecture

<p align="center">
  <img src="plot/A2MC_Architecture.png" width="100%" alt="A2MC architecture: orchestrator state machine over reasoning, phase scripts, and shared tools">
</p>

## The 7-phase workflow

| Phase | Name | Purpose | AI API call (online loop)? |
|-------|------|---------|------------|
| 0 | DESIGN | Morris/Sobol sampling, create cases, submit to HPC | Yes |
| 1 | EXPLORATION | Extract Y matrix, run sensitivity analysis | Yes |
| 2 | SCREENING | Rank ensemble by validation targets | Yes |
| 3 | DIAGNOSIS | Root cause analysis, edge case detection | Yes |
| 4 | HYPOTHESIS | Generate testable hypotheses, then design experiments OR test them on existing data | Yes |
| 5 | TESTING | Run designed experiments on HPC | No |
| 6 | REFINEMENT | Evaluate results, extract lessons, check equifinality | Yes |
| 7 | CONVERGED | Final optimal configuration | - |

**What the last column means.** It marks whether the **online** agent (`orchestrator.py --run`) makes an **AI API call** in that phase, which is not the same as whether the phase is AI-driven. **Offline, every phase is agent-driven** — the interactive agent reasons through Phase 5 as much as any other, designing the variants, verifying the parameter files, deciding what to submit and reading the census (`phase5-testing` / `offline-testing-workflow`). Phase 5 is marked "No" only because the online loop reaches it with the experiment already designed in Phase 4, so it executes rather than re-reasons. Same for the "[HPC Wait]" row where one appears: waiting needs no API call, and monitoring it offline is still judgement.

Non-linear iteration paths avoid unnecessary HPC computation: **Phase 4 → Phase 3** (skip testing when existing data can test the hypothesis), **Phase 6 → Phase 3** (rethink when results disprove the hypothesis), **Phase 6 → Phase 0** (redesign when the parameter space needs expansion). These are organized as three nested loops — calibration round (Phase 0→7), experiment cycle (Phase 3→4→5→6→3), and skip-testing (Phase 3↔4).

Full per-phase behavior, diagnostic-tool inventory, and the three-level iteration counters are in the [User Guide → 7-phase workflow](docs/a2mc_reference/user_guide.md#4-the-7-phase-workflow-in-detail).

---

## Quick Start (online agent)

```bash
# 0. Wire the clone once (things git cannot carry: commit hooks, author name, ...)
scripts/setup_clone.sh && python3 tools/whoami.py --set "Your Name" && python3 tools/check_clone_setup.py

# 1. Create a case from your model's template (never cp -r: it keeps the template's config name)
python tools/create_use_case.py --list
python tools/create_use_case.py --model <model> --case YourSite

# 2. Fill in the case's site config, targets and parameter list (every <PLACEHOLDER>).
#    EcoSIM, PFLOTRAN, ATS, DVM-DOS-TEM, ecosys: the model checkout, binary, HPC account and output root go in the SITE config.
#    ELM-FATES: the E3SM checkout (A2MC_E3SM_ROOT) and HPC project go in a2mc_config.sh.

# 3. Set the API key for your provider (one-time)
echo 'export ANTHROPIC_API_KEY="sk-ant-..."' >> ~/.bashrc && source ~/.bashrc

# 4. Source the site config (it loads the right machine config itself), check, and run
source use_cases/<Prefix>_YourSite/config/<model>_yoursite_config.sh && python tools/check_setup_ready.py
python orchestrator.py --run                     # add --no-review for fully autonomous
```

`A2MC_MODEL_PATH` (your model checkout root) is **required**: A2MC reads its commit and selects the matching knowledge profile. For ELM-FATES it defaults to `A2MC_E3SM_ROOT`; for the other models the site config sets it. AI reasoning (phases 2, 3, 4, 6) needs the API key for your chosen provider (`anthropic`, `openai`, or `cborg`). The offline quick start below does all of this with you.

Full setup — every config field, provider/model table, installation on NERSC Perlmutter, and all run/resume options — is in the [User Guide → Installation](docs/a2mc_reference/user_guide.md#1-installation-and-setup-nersc-perlmutter), [Configuration](docs/a2mc_reference/user_guide.md#2-configuration-reference), and [Running the workflow](docs/a2mc_reference/user_guide.md#3-running-the-workflow).

---

## Quick Start (offline agent)

The offline agent is any coding-agent harness (e.g. Claude Code) opened in a clone of this repo. There is nothing to launch — you open the repo and talk to it.

**First time?** The [Getting Started tutorial](https://jingtao-lbl.github.io/A2MC/tutorial/A2MC_Getting_Started.html) walks through this section step by step, including the two things it assumes are already done: installing Claude Code, and building the Python environment at `~/a2mc_env`.

```bash
# 1. Clone and open the repo in a coding agent that reads AGENTS.md
git clone https://github.com/jingtao-lbl/A2MC.git && cd A2MC   # CIME model? clone A2MC-elm instead

# 2. Ask the repo which setup step you are at (needs nothing sourced)
python3 tools/check_stage_ready.py
```

**First time?** Just tell the agent **"set up A2MC"** (or "help me get started"). Setup is three skills, each with one job:

| skill | runs | does |
|---|---|---|
| [`a2mc-init`](.claude/skills/a2mc-init/SKILL.md) | once per clone | wires the clone (commit hooks, your name), gets your model built and verified on this machine, writes the machine config, and routes you on |
| [`onboard-model`](.claude/skills/onboard-model/SKILL.md) | once per new model | teaches A2MC a model it does not have yet |
| [`onboard-case`](.claude/skills/onboard-case/SKILL.md) | once per case | interviews you from your science goal, drafts the research plan, builds your case and parameter list, and hands off to Phase 0 |

After that, every session starts with `onboard-session`.

On startup the harness auto-loads the operating contract ([`AGENTS.md`](AGENTS.md)) and the capability catalog of skills in `.claude/skills/`. Then drive it by conversation — the agent resolves the active mode (`python tools/describe_mode.py`), matches your request to an applicable skill, or reasons from the shared tools, memory, and RAG knowledge:

```text
"Set up A2MC" (first-time setup)                -> a2mc-init
"Set up a new case / calibrate <model> at <site>" -> onboard-case
"Add a new model to A2MC"                       -> onboard-model
"Catch up — where did we leave off?"           -> onboard-session
"Screen the ensemble and diagnose the misses"  -> phase2-screening / phase3-diagnosis
"Run a parameter-sweep experiment for X"        -> offline-testing-workflow   (ELM/FATES)
"Run or test an EcoSIM ensemble/probe"          -> ecosim-run-workflow        (EcoSIM)
"Review and promote the pending proposals"     -> curate-knowledge
"Restart the jobs that failed in this ensemble" -> restart-failed-jobs
```

No API key or `orchestrator.py` run is needed — the reasoning happens in your coding agent. Full skills index: [`docs/a2mc_reference/skills_catalog.md`](docs/a2mc_reference/skills_catalog.md); operating rules: [`AGENTS.md`](AGENTS.md).

---

## Knowledge system

A2MC encodes the same FATES/ELM knowledge in three tiers so the AI can reach it via multiple paths:

| Tier | Location | Purpose |
|------|----------|---------|
| **Static Documentation** | `docs/fates-knowledge-base/` | Human reference, RAG indexing |
| **RAG/GraphRAG** | `rag/{chroma_db,graphs,metadata}/<profile>/` | AI semantic search + graph traversal — **version-aware** and **configuration-aware** |
| **Adaptive Memory** | `memory/gained_knowledge/` | AI reasoning context, learned discoveries |

The RAG/GraphRAG tier auto-detects the user's E3SM/ELM-FATES checkout (via `A2MC_MODEL_PATH`) and loads the matching knowledge profile (**version-aware**, v2.90+), filters every chunk to the active simulation mode — FATES on/off, PARTEH carbon-only vs CNP, ECA vs RD, fire/hydraulics/logging on/off (**configuration-aware**, v2.91/v2.92), and can auto-rebuild the profile when the checkout drifts (**drift-aware**, v2.98). Two milestones ship: `api-43-1` (canonical) and `api-31-0` (legacy / Kougarok manuscript reproducibility).

The **Adaptive Memory** system learns across sessions: generic FATES insights in `memory/gained_knowledge/` and site-specific discoveries under `use_cases/{Model}_{Case}/memory/`, with generalizable lessons promoted from site to generic. At diagnosis/hypothesis time, RAG knowledge, adaptive memory, and current task data are combined into the reasoning prompt (failed approaches marked "DO NOT REPEAT").

Details: [User Guide → Knowledge system](docs/a2mc_reference/user_guide.md#6-knowledge-system) and [Adaptive Memory](docs/a2mc_reference/user_guide.md#7-adaptive-memory-system).

---

## Documentation

- [**Getting Started tutorial**](https://jingtao-lbl.github.io/A2MC/tutorial/A2MC_Getting_Started.html) — the step-by-step walkthrough from a bare machine to a case ready for its first round (in a clone: `docs/tutorial/A2MC_Getting_Started.html`)
- [**A2MC User Guide**](docs/a2mc_reference/user_guide.md) — full operational reference (config, phases, modules, knowledge system, state, cost, reporting)
- [`docs/a2mc_graph/A2MC_Config_Card.md`](docs/a2mc_graph/A2MC_Config_Card.md) — every configuration variable: what it means, which layer sets it, which setup step asks for it, and how each model binds the shared names
- [`AGENTS.md`](AGENTS.md) — operating contract for the offline interactive agent
- [`docs/a2mc_reference/skills_catalog.md`](docs/a2mc_reference/skills_catalog.md) — offline-agent skills catalog
- `docs/a2mc_reference/` — mode-aware workflow, version association, validation playbook, RAG build roadmap, FATES data reference
- `docs/fates-knowledge-base/` — FATES documentation (official docs + codebase wiki)
- `use_cases/ELM-FATES_Kougarok/README.md` — a complete worked example (Arctic tundra, NGEE-Arctic)

---

## Citation

If you use A2MC in your work, please cite the software release:

> Tao, J. (2026). *A2MC: Agentic Adaptive Multi-Target Calibration.* Zenodo software release. Autonomous 7-phase calibration framework for the E3SM Land Model (ELM) combining LLM reasoning, a curated knowledge base, hybrid RAG/GraphRAG retrieval, and persistent adaptive memory. https://doi.org/10.5281/zenodo.19194999

```bibtex
@software{tao_a2mc_2026,
  author    = {Tao, Jing},
  title     = {{A2MC}: Agentic Adaptive Multi-Target Calibration},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.19194999},
  url       = {https://github.com/jingtao-lbl/A2MC-elm},   % the DOI is registered against A2MC-elm
  note      = {Autonomous 7-phase calibration framework for the E3SM Land Model (ELM)
               combining LLM reasoning, a curated knowledge base, hybrid RAG/GraphRAG
               retrieval, and persistent adaptive memory}
}
```

A dedicated methods paper on A2MC is in preparation; this section will be updated with the article citation once it is available.

---

## References

- [CAF Agent of the Week #7 — A2MC](https://github.com/AI-ModCon/BaseCAF_agent_of_the_week/blob/main/AotW-05-A2MC.md)


---

## Contact

**Author:** Jing Tao <br>
**Email:** jingtao@lbl.gov <br>
**Project:** NGEE-Arctic and Belowground Biogeochemistry SFA. <br>
**GitHub:** https://github.com/jingtao-lbl/A2MC (non-CIME line) · https://github.com/jingtao-lbl/A2MC-elm (CIME line)

"""ATS ModelDataset registry.

One entry, the ATS milestone profile `ats-88356cde`, pinned to ATS commit `88356cde`
(`ats-1.5.0-41-g88356cde`, built inside Amanzi `0fabde95e`): the build the first ATS case,
Hubbard Brook Watershed 1, runs.

Path notes:
    - `wiki_paths` points at the committed, commit-pinned ATS codebase wiki at that commit.
    - `parameter_file` points at the knowledge base's example deck,
      `docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml`: the hydrology-only
      derivation of the Hubbard Brook W1 deck. ATS has no model-wide parameter file; a deck IS the
      parameter surface, and parameters are keyed by their address in it, so the knowledge graph is
      built from one real deck (its README says what the copy is and is not).
    - `output_cdl` points at the AVAILABLE output surface: the registry
      `docs/ats-knowledge-base/ats_output_info_88356cde.cdl`, built by
      `scripts/extract_ats_outputs.py` from the anchored ATS source and the fixture decks. ATS
      writes no NetCDF history tape, so this CDL is synthesized, not dumped; it is the union of
      every source-declared default field key and each deck's evaluators and PK primaries, each
      tagged `:provenance` and `:status`. Regenerate it, never hand-edit it. What one deck
      REQUESTS (its `observations` block) is a different question, answered by `ATSOutputParser`
      on the `.xml`.
    - `curated_yaml` is the curated seed, `models/ats/curated_seed.yaml`.
    - RAG output paths follow the per-profile convention (no clobbering of the FATES/EcoSIM profiles).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from ..base import ModelDataset


ATS_DATASETS: Dict[str, ModelDataset] = {
    "ats-88356cde": ModelDataset(
        model_name="ats",
        version="ats-88356cde",
        wiki_paths=(
            Path("docs/ats-knowledge-base/ats-codebase-wiki-88356cde"),
        ),
        parameter_file=Path(
            "docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml"
        ),
        output_cdl=Path(
            "docs/ats-knowledge-base/ats_output_info_88356cde.cdl"
        ),
        curated_yaml=Path("models/ats/curated_seed.yaml"),
        vector_persist_dir=Path("rag/chroma_db/ats-88356cde"),
        graph_path=Path("rag/graphs/ats-88356cde.json"),
        metadata_path=Path("rag/metadata/ats-88356cde.json"),
        description=(
            "ATS at commit 88356cde (ats-1.5.0-41-g88356cde, built in Amanzi 0fabde95e), the build "
            "the Hubbard Brook Watershed 1 study ran. Hydrology adapter; knowledge graph built from "
            "the study's hydrology-only deck."
        ),
        upstream_url="https://github.com/amanzi/ats/tree/88356cde248b3e6dacd53557271eb7bfb30c7ee3",
        canonical=False,   # FATES api-43-1 remains the canonical default
        legacy=False,
    ),
}

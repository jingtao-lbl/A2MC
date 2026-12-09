"""ecosys ModelDataset registry.

One entry, for the profile `ecosys-8e15619`: the model's `master` branch at commit `8e15619`
(`v1.1-9-g8e15619`), the commit the first build on this machine was made from.

Every input is committed in this repository, so the knowledge base builds with no model checkout
and no case:
  - `parameter_file` is one of the model's own plant-type files, a byte copy of the shipped sample
    case's `ndlf62` at the commit (`docs/ecosys-knowledge-base/sample_inputs_8e15619/`). The fields
    of every plant-type file, with their meanings and source lines, are the field map
    `docs/ecosys-knowledge-base/ecosys_input_fields_8e15619.yaml`, which `EcosysParameterParser` reads.
  - `output_cdl` is the output registry `docs/ecosys-knowledge-base/ecosys_output_info_8e15619.yaml`;
    the model has no output CDL, since a run writes text files.

Author: Jing Tao with Claude
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from ..base import ModelDataset

_KB = Path("docs/ecosys-knowledge-base")

ECOSYS_DATASETS: Dict[str, ModelDataset] = {
    "ecosys-8e15619": ModelDataset(
        model_name="ecosys",
        version="ecosys-8e15619",
        wiki_paths=(_KB / "ecosys-codebase-wiki-8e15619",),
        parameter_file=_KB / "sample_inputs_8e15619" / "ndlf62",
        output_cdl=_KB / "ecosys_output_info_8e15619.yaml",
        curated_yaml=Path("models/ecosys/curated_seed.yaml"),
        vector_persist_dir=Path("rag/chroma_db/ecosys-8e15619"),
        graph_path=Path("rag/graphs/ecosys-8e15619.json"),
        metadata_path=Path("rag/metadata/ecosys-8e15619.json"),
        description="ecosys master at 8e15619 (v1.1-9-g8e15619)",
        upstream_url="https://github.com/jinyun1tang/ECOSYS/tree/8e15619314a09668ccac0b515783b023cdb6dab6",
        canonical=True,
    ),
}

"""DVM-DOS-TEM ModelDataset registry.

One entry, for the profile `dvmdostem-a0d37bcb`: the model's `develop` branch at commit `a0d37bcb`
(`v0.8.4-76-ga0d37bcb`), the commit the first build on this machine was made from.

Every input is committed in this repository, so the knowledge base builds with no model checkout
and no case:

  - `parameter_file` is a FOLDER, a byte copy of the model's `parameters/cmt_*.txt` at the commit.
    `DvmdostemParameterParser` takes a folder and a community type.
  - `output_cdl` is the JSON registry `scripts/extract_dvmdostem_outputs.py` writes from the model's
    `config/output_spec.csv`; the model has no output CDL, since a run writes one NetCDF file per
    variable.

Author: Jing Tao with Claude
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from ..base import ModelDataset

_KB = Path("docs/dvmdostem-knowledge-base")

DVMDOSTEM_DATASETS: Dict[str, ModelDataset] = {
    "dvmdostem-a0d37bcb": ModelDataset(
        model_name="dvmdostem",
        version="dvmdostem-a0d37bcb",
        wiki_paths=(_KB / "dvmdostem-codebase-wiki-a0d37bcb",),
        parameter_file=_KB / "parameters_a0d37bcb",
        output_cdl=_KB / "dvmdostem_output_info_a0d37bcb.json",
        curated_yaml=Path("models/dvmdostem/curated_seed.yaml"),
        vector_persist_dir=Path("rag/chroma_db/dvmdostem-a0d37bcb"),
        graph_path=Path("rag/graphs/dvmdostem-a0d37bcb.json"),
        metadata_path=Path("rag/metadata/dvmdostem-a0d37bcb.json"),
        description="DVM-DOS-TEM develop at a0d37bcb (v0.8.4-76-ga0d37bcb)",
        upstream_url="https://github.com/uaf-arctic-eco-modeling/dvm-dos-tem/tree/a0d37bcb002c0ab74eecf46f1124a26d446bea27",
        canonical=True,
    ),
}

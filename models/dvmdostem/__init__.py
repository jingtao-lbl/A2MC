"""The DVM-DOS-TEM adapter for A2MC (adapter key `dvmdostem`, case prefix `DVM-DOS-TEM`).

Importing this package registers the model's backend with A2MC's registry. What the model is and
how the adapter treats it: README.md; how to build and run it: BUILD.md.
"""

from __future__ import annotations

from .backend import DvmdostemBackend
from .datasets import DVMDOSTEM_DATASETS
from .spec import DVMDOSTEM_SPEC

from .. import registry

registry.register_model(DvmdostemBackend())
for _ds in DVMDOSTEM_DATASETS.values():
    registry.register_dataset(_ds)

__all__ = [
    "DVMDOSTEM_SPEC",
    "DvmdostemBackend",
    "DVMDOSTEM_DATASETS",
]

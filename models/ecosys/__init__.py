"""The ecosys adapter for A2MC (adapter key `ecosys`, case prefix `Ecosys`).

Importing this package registers the model's backend with A2MC's registry. What the model is and
how the adapter treats it: README.md; how to build and run it: BUILD.md.
"""

from __future__ import annotations

from .backend import EcosysBackend
from .datasets import ECOSYS_DATASETS
from .spec import ECOSYS_SPEC

from .. import registry

registry.register_model(EcosysBackend())
for _ds in ECOSYS_DATASETS.values():
    registry.register_dataset(_ds)

__all__ = [
    "ECOSYS_SPEC",
    "EcosysBackend",
    "ECOSYS_DATASETS",
]

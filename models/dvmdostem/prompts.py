"""Domain text for AI prompts about DVM-DOS-TEM.

`DOMAIN_SUMMARY` is the model in one paragraph, the same text the spec carries. It states only
what was read from the source and the model's own files; the mechanisms a calibration reasons
about are added with the curated seed.

Author: Jing Tao with Claude
"""
from __future__ import annotations

from .spec import DVMDOSTEM_SPEC

DOMAIN_SUMMARY = DVMDOSTEM_SPEC.domain_summary

"""DVM-DOS-TEM version association: a checkout is identified by its git commit.

The model is versioned by git: release tags (`v0.8.4`) and, between them, commits on `develop`.
The binary stamps `git describe` into itself (`dvmdostem --sha` prints `v0.8.4-76-ga0d37b`), so
the description is kept beside the commit. A knowledge-base profile is `dvmdostem-<commit8>`.

How far a checkout is from a profile's commit: the same commit needs nothing (T1); another
commit on the same release tag is a patch, where a parameter or output can have been added (T2);
another release tag is a new base (T3).

Author: Jing Tao with Claude
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from ..base import BumpTierClassifier, MilestoneMetadata, ModelVersion, ModelVersionDetector, Tier


@dataclass
class DvmdostemVersion(ModelVersion):
    commit_sha: str = ""            # full 40-character sha
    commit_short: str = ""          # 8 characters, used in the profile label
    describe: str = ""              # git describe --tags, e.g. v0.8.4-76-ga0d37bcb
    tag: str = ""                   # the nearest release tag, e.g. v0.8.4
    detected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def label(self) -> str:
        return f"dvmdostem-{self.commit_short}" if self.commit_short else "dvmdostem-unknown"

    def to_dict(self) -> Dict[str, Any]:
        return {"commit_sha": self.commit_sha, "commit_short": self.commit_short, "describe": self.describe,
                "tag": self.tag, "detected_at": self.detected_at.isoformat(timespec="seconds")}


def _git(path: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


class DvmdostemVersionDetector(ModelVersionDetector):
    """Reads the commit, its description and nearest tag from a dvm-dos-tem source checkout."""

    def detect_from_checkout(self, checkout_path: Path) -> DvmdostemVersion:
        path = Path(checkout_path)
        sha = _git(path, "rev-parse", "HEAD")
        if not sha:
            raise ValueError(f"{path} is not a git checkout: no commit could be read")
        return DvmdostemVersion(commit_sha=sha, commit_short=sha[:8],
                                describe=_git(path, "describe", "--tags", "--always"),
                                tag=_git(path, "describe", "--tags", "--abbrev=0"))


class DvmdostemBumpTierClassifier(BumpTierClassifier):
    def classify(self, milestone_version: DvmdostemVersion, current_version: DvmdostemVersion) -> str:
        if milestone_version.commit_sha and milestone_version.commit_sha == current_version.commit_sha:
            return Tier.T1
        if milestone_version.tag and milestone_version.tag == current_version.tag:
            return Tier.T2
        return Tier.T3


@dataclass
class DvmdostemMilestoneMetadata(MilestoneMetadata):
    """The model's block of a `rag/milestones.json` entry, kept as written."""
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "DvmdostemMilestoneMetadata":
        return cls(raw=dict(d))

    def to_dict(self) -> Dict[str, Any]:
        return dict(self.raw)

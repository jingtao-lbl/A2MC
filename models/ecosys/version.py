"""ecosys version association: a checkout is identified by its git commit.

The model is versioned by git: release tags (`v1.0`, `v1.1`) and commits on `master` after them
(`git describe` gives `v1.1-9-g8e15619` for the commit this adapter was built against). The
README names a separate branch, `master.vfire`, "the 2024 release"; it does not descend from
`master`'s head, so it is another line of the code, not a later version of the same one.

A knowledge-base profile is `ecosys-<commit7>`, seven characters, the length `git` abbreviates to
in this repository and the length of the archive label (`master_8e15619`).

How far a checkout is from a profile's commit: the same commit needs nothing (T1); another
commit with the same nearest release tag is a patch, where a parameter, an output or a line
number can have changed (T2); another release tag, or another line such as `master.vfire`, is a
new base (T3).

Author: Jing Tao with Claude
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from ..base import BumpTierClassifier, MilestoneMetadata, ModelVersion, ModelVersionDetector, Tier

SHORT = 7


@dataclass
class EcosysVersion(ModelVersion):
    commit_sha: str = ""            # full 40-character sha
    commit_short: str = ""          # 7 characters, used in the profile label
    describe: str = ""              # git describe --tags, e.g. v1.1-9-g8e15619
    tag: str = ""                   # the nearest release tag, e.g. v1.1
    detected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def label(self) -> str:
        return f"ecosys-{self.commit_short}" if self.commit_short else "ecosys-unknown"

    def to_dict(self) -> Dict[str, Any]:
        return {"commit_sha": self.commit_sha, "commit_short": self.commit_short, "describe": self.describe,
                "tag": self.tag, "detected_at": self.detected_at.isoformat(timespec="seconds")}


def _git(path: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


class EcosysVersionDetector(ModelVersionDetector):
    """Reads the commit, its description and nearest tag from an ecosys source checkout."""

    def detect_from_checkout(self, checkout_path: Path) -> EcosysVersion:
        path = Path(checkout_path)
        sha = _git(path, "rev-parse", "HEAD")
        if not sha:
            raise ValueError(f"{path} is not a git checkout: no commit could be read")
        return EcosysVersion(commit_sha=sha, commit_short=sha[:SHORT],
                             describe=_git(path, "describe", "--tags", "--always"),
                             tag=_git(path, "describe", "--tags", "--abbrev=0"))


class EcosysBumpTierClassifier(BumpTierClassifier):
    def classify(self, milestone_version: EcosysVersion, current_version: EcosysVersion) -> str:
        if milestone_version.commit_sha and milestone_version.commit_sha == current_version.commit_sha:
            return Tier.T1
        if milestone_version.tag and milestone_version.tag == current_version.tag:
            return Tier.T2
        return Tier.T3


@dataclass
class EcosysMilestoneMetadata(MilestoneMetadata):
    """The model's block of a `rag/milestones.json` entry, kept as written."""
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "EcosysMilestoneMetadata":
        return cls(raw=dict(d))

    def to_dict(self) -> Dict[str, Any]:
        return dict(self.raw)

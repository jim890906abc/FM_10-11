"""Load the versioned YAML configuration in config/ (instruments, zones, execution)."""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"


@cache
def load(name: str) -> dict[str, Any]:
    """Return the parsed config/<name>.yaml (``name`` in {"instruments", "zones", "execution"})."""
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def instrument(root: str) -> dict[str, Any]:
    """Spec of a tradable micro root, e.g. ``instrument("MNQ")["tick_value"] == 0.5``."""
    spec = load("instruments")
    if root not in spec:
        raise KeyError(f"unknown or non-tradable root {root!r}; tradable: {sorted(spec)}")
    return spec[root]


def micro_for_research_root(research_root: str) -> str:
    """Map a full-size research root (e.g. "NQ") to its tradable micro (e.g. "MNQ")."""
    for micro, spec in load("instruments").items():
        if spec.get("research_root") == research_root or micro == research_root:
            return micro
    raise KeyError(research_root)

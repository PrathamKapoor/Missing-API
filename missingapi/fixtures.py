"""Load frozen fixture bundles from the repository's fixtures directory (including subfolders)."""
from __future__ import annotations

import json
from pathlib import Path

from .contract import FrozenModel

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _index() -> dict[str, Path]:
    return {p.stem.replace("_", "-"): p for p in sorted(FIXTURE_DIR.rglob("*.json"))}


def list_fixtures() -> list[str]:
    return sorted(_index())


def load_path(path: str | Path) -> FrozenModel:
    return FrozenModel.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


def load(fixture_id: str) -> FrozenModel:
    path = _index().get(fixture_id.replace("_", "-"))
    if path is None:
        raise KeyError(f"unknown fixture {fixture_id!r}")
    return load_path(path)

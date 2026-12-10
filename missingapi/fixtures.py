"""Load frozen fixture bundles from the repository's fixtures directory."""
from __future__ import annotations

import json
from pathlib import Path

from .contract import FrozenModel

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def list_fixtures() -> list[str]:
    return sorted(p.stem.replace("_", "-") for p in FIXTURE_DIR.glob("*.json"))


def load_path(path: str | Path) -> FrozenModel:
    return FrozenModel.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))


def load(fixture_id: str) -> FrozenModel:
    return load_path(FIXTURE_DIR / f"{fixture_id.replace('-', '_')}.json")

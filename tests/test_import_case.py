import csv
import json
from pathlib import Path

import pytest

from missingapi.import_case import compile_case
from missingapi.verifier import verify

ROOT = Path(__file__).resolve().parents[1] / "examples/release"
POLICY = json.loads((ROOT / "policy.json").read_text())
CSV = (ROOT / "situations.csv").read_text()


def test_release_requires_evidence_about_the_exact_build():
    model = compile_case(POLICY, csv.DictReader(CSV.splitlines()))
    assert verify(model).verdict == "INFORMATION_GAP"
    assert verify(model, ["dashboard", "same_build"]).verdict == "SUFFICIENT"
    assert verify(model, ["dashboard", "same_build"], ["same_build"]).verdict == "UNKNOWN"


@pytest.mark.parametrize("data", [CSV.splitlines()[0], CSV.replace("green", "unknown"),
                                  CSV.replace("current,", "failed,"), CSV.replace("proceed", "force"),
                                  CSV.replace("dashboard,", "id,"), CSV.replace("red,yes", "red,")])
def test_invalid_or_empty_cases_are_rejected(data):
    with pytest.raises(ValueError):
        compile_case(POLICY, csv.DictReader(data.splitlines()))

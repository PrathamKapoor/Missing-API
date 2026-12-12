import csv
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

from missingapi.contract import agent_scope
from missingapi.import_case import compile_case, main
from missingapi.verifier import verify

ROOT = Path(__file__).resolve().parents[1] / "examples/release"
POLICY = json.loads((ROOT / "policy.json").read_text())
CSV = (ROOT / "situations.csv").read_text()


def test_release_requires_evidence_about_the_exact_build():
    model = compile_case(POLICY, csv.DictReader(CSV.splitlines()))
    assert verify(model).verdict == "INFORMATION_GAP"
    assert verify(model, ["dashboard", "same_build"]).verdict == "SUFFICIENT"
    assert verify(model, ["dashboard", "same_build"], ["same_build"]).verdict == "UNKNOWN"


@pytest.fixture
def run_import(tmp_path, monkeypatch):
    def run(data, policy=POLICY, *, bom=False):
        policy_file = tmp_path / "policy.json"
        source = tmp_path / "situations.csv"
        output = tmp_path / "imported.json"
        encoding = "utf-8-sig" if bom else "utf-8"
        policy_file.write_text(json.dumps(policy), encoding=encoding)
        source.write_text(data, encoding=encoding)
        monkeypatch.setattr(sys, "argv", ["import_case", str(policy_file), str(source), str(output)])
        main()
        return json.loads(output.read_text(encoding="utf-8"))
    return run


@pytest.mark.parametrize(("data", "message"), [
    pytest.param(CSV.replace("dashboard,", "wrong,"), "Expected unique CSV columns", id="wrong-header"),
    pytest.param(CSV.replace("dashboard,", ""), "Expected unique CSV columns", id="missing-header"),
    pytest.param(CSV.replace("dashboard,", "id,"), "Expected unique CSV columns", id="duplicate-header"),
    pytest.param(CSV.replace("current,", "failed,"), "world ids are used more than once: failed", id="duplicate-row-id"),
    pytest.param(CSV.replace("green", "unknown"), "Unknown dashboard value at line 2", id="vocabulary"),
    pytest.param(CSV.replace(",green,", ", green,"), "padded cells at line 2", id="padded-cell"),
    pytest.param(CSV.replace("red,yes", "red,yes,extra"), "extra or padded cells at line 4", id="extra-cell"),
    pytest.param(CSV.replace("red,yes", "red"), "missing, extra or padded cells at line 4", id="missing-cell"),
    pytest.param(CSV.replace("red,yes", "red,"), "missing, extra or padded cells at line 4", id="empty-cell"),
    pytest.param("", "Expected unique CSV columns", id="empty-file"),
    pytest.param(CSV.splitlines()[0], "Supply at least one reviewed situation", id="header-only"),
    pytest.param(CSV.replace("proceed", "force"), "actions outside the decision contract: force", id="action-id"),
])
def test_invalid_or_empty_cases_exit_with_argparse_error(run_import, tmp_path, capsys, data, message):
    with pytest.raises(SystemExit) as caught:
        run_import(data)
    assert caught.value.code == 2
    assert message in capsys.readouterr().err
    assert not (tmp_path / "imported.json").exists()


def test_bom_and_dash_for_no_valid_action_are_supported(run_import, capsys):
    result = run_import(CSV.replace(",proceed,", ",-,"), bom=True)
    assert result["worlds"][0]["valid_actions"] == []
    assert capsys.readouterr().out.startswith("TASK_INFEASIBLE ")


def test_candidate_vocabulary_is_checked(run_import, capsys):
    policy = deepcopy(POLICY)
    policy["candidates"] = [{
        "id": "attestation", "label": "Build attestation", "provider": "Internal",
        "source": "Build records", "derivation": "Compare signatures", "output_type": "status",
        "status_vocabulary": ["verified"], "permitted": True, "cost": {},
    }]
    header, *rows = CSV.splitlines()
    data = "\n".join([header + ",attestation", *(row + ",bogus" for row in rows)])
    with pytest.raises(SystemExit) as caught:
        run_import(data, policy)
    assert caught.value.code == 2
    assert "Unknown attestation value at line 2" in capsys.readouterr().err


def test_role_restricted_observation_is_imported_but_excluded_from_investigator_scope(run_import):
    policy = deepcopy(POLICY)
    policy["observations"][0]["allowed_roles"] = ["service_owner"]
    result = run_import(CSV, policy)
    assert result["observations"][0]["allowed_roles"] == ["service_owner"]
    assert result["worlds"][0]["obs"]["dashboard"] == "green"
    model = compile_case(policy, csv.DictReader(CSV.splitlines()))
    assert "dashboard" not in agent_scope(model)
    assert "dashboard" in agent_scope(model, role="service_owner")

"""Regressions for the Round One acceptance audit, through the entry points a reviewer would use:
the offline CLI, the HTTP service, saved bundles and the evaluator script."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from missingapi import fixtures
from missingapi.contract import FrozenModel, agent_scope
from missingapi.replay import main as cli

REPO = Path(__file__).resolve().parent.parent
LOOKUP = "nv_interline_lookup"


def source():
    return json.loads((REPO / "fixtures" / "airline_last_seat.json").read_text(encoding="utf-8"))


def write(folder, data, name="airline_last_seat.json"):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def lookup_for_reviewers_only():
    data = source()
    for o in data["observations"]:
        if o["id"] == LOOKUP:
            o["in_inventory"], o["allowed_roles"] = True, ["service_owner"]
    return data


def undeclared_action():
    data = source()
    for w in data["worlds"]:
        w["valid_actions"] = ["allocate_bus_seat"]
    return data


def run_cli(capsys, *args):
    code = cli([str(a) for a in args])
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.fixture
def service(tmp_path, monkeypatch):
    """The real app, loading fixtures from a folder the test controls."""
    from missingapi.api import create_app

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(fixtures, "FIXTURE_DIR", tmp_path / "fixtures")
    return TestClient(create_app(tmp_path / "store"))


HEADERS = {"X-Principal": "investigator-test", "X-Role": "investigator"}


def create(client, fixture_id="airline-last-seat"):
    return client.post("/api/audits", headers=HEADERS, json={"fixture_id": fixture_id, "idempotency_key": "k"})


# 1. Role scope: the service, the CLI default, repair search and bundles must agree on what the agent sees.

def test_role_restricted_lookup_is_outside_every_default_scope(tmp_path, capsys, service):
    data = lookup_for_reviewers_only()
    path = write(tmp_path / "fixtures", data)
    model = FrozenModel.model_validate(data)
    assert LOOKUP not in agent_scope(model)

    response = create(service)
    assert response.status_code in (200, 201), response.text
    url = "/api/audits/" + response.json()["audit_id"]
    served = service.post(url + "/verify", headers=HEADERS).json()
    served_repair = service.post(url + "/repairs", headers=HEADERS).json()

    code, out, _ = run_cli(capsys, "verify", path, "--json")
    offline = json.loads(out)
    assert code == 0
    assert offline["verdict"] == served["verdict"] == "INFORMATION_GAP"
    assert offline["scope"] == agent_scope(model) and LOOKUP not in offline["scope"]
    assert offline["reviewer_only"] == []

    code, out, _ = run_cli(capsys, "repairs", path, "--json")
    repair = json.loads(out)
    # Same base scope and verdict. The final repair verdict differs by design: the service also holds back
    # candidates awaiting the partner's unconfirmed status mapping (AS-4) until the steward answers.
    assert repair["base_scope"] == served_repair["base_scope"] == offline["scope"]
    assert repair["base_verdict"] == served_repair["base_verdict"] == "INFORMATION_GAP"

    bundle = tmp_path / "bundle.json"
    assert run_cli(capsys, "bundle", path, "--out", bundle)[0] == 0
    saved = json.loads(bundle.read_text(encoding="utf-8"))
    assert saved["scope"] == offline["scope"] and saved["finding"]["verdict"] == "INFORMATION_GAP"
    assert run_cli(capsys, "check", bundle)[0] == 0


def test_an_explicit_reviewer_scope_is_labelled_as_a_what_if(tmp_path, capsys):
    path = write(tmp_path, lookup_for_reviewers_only())
    scope = ",".join([*agent_scope(fixtures.load_path(path)), LOOKUP])

    code, out, _ = run_cli(capsys, "verify", path, "--scope", scope, "--json")
    finding = json.loads(out)
    assert code == 0 and finding["verdict"] == "SUFFICIENT"
    assert finding["reviewer_only"] == [LOOKUP]
    assert finding["headline"].startswith("Reviewer what-if, not the agent's view")

    code, out, _ = run_cli(capsys, "verify", path, "--scope", scope)
    assert "Reviewer what-if: the investigator role cannot call nv_interline_lookup" in out


# 2. Actions outside the decision contract are rejected before either verifier runs.

def test_model_input_with_an_undeclared_action_is_rejected():
    with pytest.raises(ValidationError, match="outside the decision contract: allocate_bus_seat"):
        FrozenModel.model_validate(undeclared_action())
    data = source()
    data["contract"]["actions"].append(dict(data["contract"]["actions"][0]))
    with pytest.raises(ValidationError, match="more than once: seat_ines"):
        FrozenModel.model_validate(data)


def test_the_cli_refuses_an_undeclared_action(tmp_path, capsys):
    path = write(tmp_path, undeclared_action())
    for command in ("verify", "repairs", "bundle"):
        extra = ["--out", tmp_path / "b.json"] if command == "bundle" else []
        code, out, err = run_cli(capsys, command, path, *extra)
        assert code == 2 and out == "", command
        assert "outside the decision contract: allocate_bus_seat" in err
    assert not (tmp_path / "b.json").exists()


def test_the_service_refuses_a_fixture_with_an_undeclared_action(tmp_path, service):
    write(tmp_path / "fixtures", undeclared_action())
    response = create(service)
    assert response.status_code == 422
    assert "outside the decision contract" in response.json()["detail"]
    listed = service.get("/api/fixtures", headers=HEADERS)
    assert listed.status_code == 200 and listed.json() == []


def test_offline_replay_refuses_a_bundle_with_an_undeclared_action(tmp_path, capsys):
    path = write(tmp_path, source())
    bundle = tmp_path / "bundle.json"
    assert run_cli(capsys, "bundle", path, "--out", bundle)[0] == 0
    saved = json.loads(bundle.read_text(encoding="utf-8"))
    for w in saved["model"]["worlds"]:
        w["valid_actions"] = ["allocate_bus_seat"]
    bundle.write_text(json.dumps(saved), encoding="utf-8")
    code, out, err = run_cli(capsys, "check", bundle)
    assert code == 2 and "outside the decision contract" in err and "match" not in out


# 3. The evaluator fails unless it ran every labelled fixture exactly once.

def evaluate(fixture_dir, labels):
    return subprocess.run([sys.executable, str(REPO / "e2e" / "evaluate_independent.py"), "--offline",
                           "--fixtures", str(fixture_dir), "--labels", str(labels)],
                          cwd=REPO, capture_output=True, text=True, timeout=300)


PUBLIC_LABELS = REPO / "e2e" / "public_control_labels.json"


def test_an_empty_evaluation_fails(tmp_path):
    (tmp_path / "empty").mkdir()
    result = evaluate(tmp_path / "empty", PUBLIC_LABELS)
    assert result.returncode == 2
    assert "no fixture files" in result.stderr and "labels without a fixture" in result.stderr


def test_missing_extra_and_duplicate_fixtures_fail(tmp_path):
    one = write(tmp_path / "partial", source())
    result = evaluate(one.parent, PUBLIC_LABELS)
    assert result.returncode == 2 and "airline-interline-lag" in result.stderr

    data = source()
    data["fixture_id"] = "nobody-labelled-this"
    write(tmp_path / "extra", data)
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps({}), encoding="utf-8")
    result = evaluate(tmp_path / "extra", labels)
    assert result.returncode == 2 and "fixtures without a label: nobody-labelled-this" in result.stderr

    write(tmp_path / "dupes", source(), "a.json")
    write(tmp_path / "dupes", source(), "b.json")
    labels.write_text(json.dumps({"airline-last-seat": {"verify_verdict": "INFORMATION_GAP",
                                                         "repair_verdict": "REPAIR_FOUND"}}), encoding="utf-8")
    result = evaluate(tmp_path / "dupes", labels)
    assert result.returncode == 2 and "more than one file: airline-last-seat" in result.stderr


def test_the_public_controls_report_their_denominator():
    result = evaluate(REPO / "fixtures", PUBLIC_LABELS)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Evaluated 3 of 3 labelled fixtures." in result.stdout
    assert "mismatches=0/3" in result.stdout


# Found by the independent review lane after the first fixes.

def test_a_bundle_with_a_doctored_scope_or_what_if_label_fails_the_check(tmp_path, capsys):
    path = write(tmp_path, lookup_for_reviewers_only())
    bundle = tmp_path / "bundle.json"
    assert run_cli(capsys, "bundle", path, "--out", bundle)[0] == 0
    saved = json.loads(bundle.read_text(encoding="utf-8"))
    saved["finding"]["scope"] = [*saved["finding"]["scope"], LOOKUP]
    bundle.write_text(json.dumps(saved), encoding="utf-8")
    code, out, _ = run_cli(capsys, "check", bundle)
    assert code == 1 and "scope" in out

    model = fixtures.load_path(path)
    scope = [*agent_scope(model), LOOKUP]
    from missingapi.replay import Bundle
    from missingapi.verifier import verify
    what_if = Bundle(model=model, scope=scope, unavailable=[], finding=verify(model, scope), repair=None)
    data = json.loads(what_if.model_dump_json())
    data["finding"]["reviewer_only"] = []
    bundle.write_text(json.dumps(data), encoding="utf-8")
    code, out, _ = run_cli(capsys, "check", bundle)
    assert code == 1 and "reviewer_only" in out


def test_ids_must_be_unique_across_lookups_candidates_and_worlds():
    data = source()
    data["observations"].append(dict(data["observations"][0]))
    with pytest.raises(ValidationError, match="lookup or candidate query ids are used more than once"):
        FrozenModel.model_validate(data)
    data = source()
    data["candidates"][0]["id"] = data["observations"][0]["id"]
    with pytest.raises(ValidationError, match="used more than once"):
        FrozenModel.model_validate(data)
    data = source()
    data["worlds"][1]["id"] = data["worlds"][0]["id"]
    with pytest.raises(ValidationError, match="world ids are used more than once"):
        FrozenModel.model_validate(data)


def test_a_forbidden_candidate_in_an_explicit_scope_is_a_what_if():
    from missingapi.verifier import verify
    model = FrozenModel.model_validate(source())
    forbidden = next(c.id for c in model.candidates if not c.permitted)
    finding = verify(model, [*agent_scope(model), forbidden])
    assert finding.reviewer_only == [forbidden]
    assert finding.headline.startswith("Reviewer what-if")


def test_an_unvalidated_copy_with_duplicate_actions_is_refused_at_runtime():
    from missingapi.verifier import verify
    model = FrozenModel.model_validate(source())
    copy = model.model_copy(update={"contract": model.contract.model_copy(
        update={"actions": [*model.contract.actions, model.contract.actions[0]]})})
    with pytest.raises(ValueError, match="more than once"):
        verify(copy)


def test_an_invalid_stored_audit_is_refused_without_breaking_the_list(service):
    from missingapi.store import Store
    write(Path(fixtures.FIXTURE_DIR), source())
    good = create(service).json()["audit_id"]
    bad = service.post("/api/audits", headers=HEADERS, json={"fixture_id": "airline-last-seat", "idempotency_key": "k2"})
    bad_id = bad.json()["audit_id"]
    store = service.app.state.store
    with store.transaction(write=True) as conn:
        data = store.read(conn, bad_id)
        for w in data["model"]["worlds"]:
            w["valid_actions"] = ["allocate_bus_seat"]
        store.save(conn, data)
    listed = service.get("/api/audits", headers=HEADERS)
    assert listed.status_code == 200 and [a["audit_id"] for a in listed.json()] == [good]
    detail = service.get(f"/api/audits/{bad_id}", headers=HEADERS)
    assert detail.status_code == 409 and "no longer passes validation" in detail.json()["detail"]


def test_label_files_with_repeated_or_disguised_keys_are_refused(tmp_path):
    folder = tmp_path / "one"
    write(folder, source())
    labels = tmp_path / "labels.json"
    entry = '{"verify_verdict": "INFORMATION_GAP", "repair_verdict": "REPAIR_FOUND"}'
    labels.write_text('{"airline-last-seat": %s, "airline-last-seat": %s}' % (entry, entry), encoding="utf-8")
    result = evaluate(folder, labels)
    assert result.returncode == 2 and "repeats these keys: airline-last-seat" in result.stderr
    labels.write_text('{"_note": "comment", "airline-last-seat": %s, "_hidden-fixture": %s}' % (entry, entry), encoding="utf-8")
    result = evaluate(folder, labels)
    assert result.returncode == 2 and "labels without a fixture: _hidden-fixture" in result.stderr

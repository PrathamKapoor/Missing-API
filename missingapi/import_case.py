"""Combine a reviewed policy with a CSV of synthetic situations for offline verification."""
import argparse
import csv
import json
from pathlib import Path

from .contract import FrozenModel
from .verifier import verify


def compile_case(policy, rows):
    if policy.get("synthetic") is not True or "worlds" in policy:
        raise ValueError("Provide a synthetic policy without embedded worlds.")
    columns = [spec["id"] for key in ("observations", "candidates") for spec in policy[key]]
    expected = ["id", "label", "valid_actions", *columns]
    if len(set(expected)) != len(expected) or rows.fieldnames != expected:
        raise ValueError("Expected unique CSV columns in this order: " + ",".join(expected))
    worlds = []
    for row in rows:
        if None in row or any(not (v or "").strip() or v.strip() != v for v in row.values()):
            raise ValueError(f"Check missing, extra or padded cells at line {rows.line_num}.")
        for spec in policy["observations"]:
            values = spec.get("status_vocabulary")
            if values is not None and row[spec["id"]] not in values:
                raise ValueError(f"Unknown {spec['id']} value at line {rows.line_num}.")
        actions = [] if row["valid_actions"] == "-" else row["valid_actions"].split("|")
        worlds.append(dict(id=row["id"], label=row["label"], valid_actions=actions,
                           truth={}, obs={key: row[key] for key in columns}))
    if not worlds:
        raise ValueError("Supply at least one reviewed situation.")
    return FrozenModel.model_validate({**policy, "worlds": worlds})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("policy", "csv", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    try:
        policy = json.loads(args.policy.read_text(encoding="utf-8-sig"))
        if not isinstance(policy, dict):
            raise ValueError("Expected a JSON policy object.")
        with args.csv.open(encoding="utf-8-sig", newline="") as source:
            model = compile_case(policy, csv.DictReader(source, strict=True))
        result = verify(model)
        with args.output.open("x", encoding="utf-8") as output:
            output.write(model.model_dump_json(indent=2) + "\n")
        print(result.verdict, result.headline)
    except (KeyError, TypeError, ValueError, csv.Error, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

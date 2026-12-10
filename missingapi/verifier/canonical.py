"""Seeded metamorphic transformations of a frozen model."""
import random
import re


def permute(model, seed):
    rng = random.Random(seed)
    keys = sorted({k for w in model.worlds for result in w.obs.values()
                   if isinstance(result, dict) for k in result})
    occupied = str(model.model_dump())
    prefix = "alias"
    while prefix in occupied:
        prefix += "x"
    aliases = [f"{prefix}{i}" for i in range(len(keys))]
    rng.shuffle(aliases)
    mapping = dict(zip(keys, aliases))
    tokens = re.compile(r"(?<![a-zA-Z0-9])(" + "|".join(map(re.escape, keys)) + r")(?![a-zA-Z0-9])")

    def rename(value):
        if isinstance(value, str) and keys:
            return tokens.sub(lambda m: mapping[m[0]], value)
        if isinstance(value, list):
            return [rename(v) for v in value]
        if isinstance(value, dict):
            return {rename(k): rename(v) for k, v in value.items()}
        return value

    data = model.model_dump()
    for name in ("observations", "candidates", "contract", "admissibility", "worlds"):
        # Keep schema field names intact. Only data-bearing keys are identifiers.
        if name == "worlds":
            for w in data[name]:
                for field in ("obs", "truth", "valid_actions"):
                    w[field] = rename(w[field])
        elif name == "contract":
            for action in data[name]["actions"]:
                action["id"] = rename(action["id"])
        else:
            for record in data[name]:
                for field in ("id", "field", "value", "match", "derivable_from_existing"):
                    if field in record:
                        record[field] = rename(record[field])
    rng.shuffle(data["worlds"])
    for i, world in enumerate(data["worlds"]):
        world["id"] = f"world-{seed}-{i}"
    return type(model).model_validate(data)

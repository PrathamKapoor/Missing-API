from ..contract import CrossCheck, canonical_json


def cross_check(worlds, scope, covered):
    try:
        import z3
    except ImportError:
        return CrossCheck(engine="unavailable", result="skipped", agrees=None)
    ctx = z3.Context()
    solver = z3.Solver(ctx=ctx)
    codes = {}
    previous = {}
    for i, world in enumerate(worlds):
        action = z3.Int(f"action_{i}", ctx=ctx)
        solver.add(z3.Or([action == codes.setdefault(a, len(codes)) for a in world.valid_actions]))
        values = tuple(canonical_json(world.obs[k]) for k in scope)
        if values in previous:
            solver.add(action == previous[values])
        else:
            previous[values] = action
    result = str(solver.check())
    expected = "sat" if covered else "unsat"
    return CrossCheck(engine="z3", result=result, agrees=result == expected,
                      detail=f"Explicit result {expected}, solver result {result}.")

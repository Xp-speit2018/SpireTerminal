"""Offline route regression. Pass terminal save files, never original .run summaries.

Restore only the saved room, solve in a disposable worker, then run the
first published winning candidate and the final plan on separate restores.
No progress writes or fallback to replaying the entire run.
"""
import argparse
import json
from pathlib import Path
import mobile as m


def check(path, seconds):
    state = json.loads(path.read_bytes())
    cp = state["checkpoint"]
    src = m.load_checkpoint(cp, state)
    opts = dict(MaxCombatSolveSeconds=seconds, SearchMaxDegreeOfParallelism=2,
                **{key: seconds for key in m.so.ROOMS})

    def worker(setup=None):
        p = m.spawn(state, True, True, solver=True, setup=setup)
        try:
            m.read_raw(p)
            return p, m.restore_at(p, src, state["moves"], cp["target"])
        except Exception:
            p.terminate()
            raise

    p, d = worker()
    try:
        if not m.combat(d):
            raise ValueError("checkpoint outside combat")
        if m.turn_setup(d):
            p.terminate()
            p, d = worker((d["floor"], d["round"], opts))
        offers = []

        def progress(plan):
            if not offers and plan.get("won") and plan.get("actions"):
                if not m.turn_setup(d) or plan.get("setupChoices"):
                    offers.append(plan)

        result = m.read_solution(p, opts, progress)
        if not result.get("solver"):
            raise ValueError(result.get("error"))
    finally:
        p.terminate()
    failed = False
    for mode, plan in (("freeze", next(iter(offers), None)), ("final", result)):
        if not plan or not plan.get("won"):
            print(path.name, mode, "no winning candidate")
            continue
        p, root = worker()
        try:
            game = object.__new__(m.Game)
            moves, hp, turn, *_ = game.apply_plan(p, root, plan)
            print(path.name, mode, state["hero"], root["floor"], len(moves), hp, turn)
        except Exception as exc:
            failed = True
            print(path.name, mode, "FAILED", exc)
        finally:
            p.terminate()
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("saves", nargs="+", type=Path)
    parser.add_argument("--seconds", type=int, default=3)
    args = parser.parse_args()
    errors = 0
    for save in args.saves:
        try:
            errors += check(save, args.seconds)
        except Exception as exc:
            print(save.name, "ERROR", exc)
            errors += 1
    raise SystemExit(bool(errors))

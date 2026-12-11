"""B5: scale benchmark for both solver backends.

Builds a 500+/2000+ arc synthetic DAG and times ``plan_dijkstra`` and
``plan_ortools`` over the same world. Prints a table plus the machine specs used.
No performance claim should be made without re-running this.

Run: ``python -m evals.scale.benchmark [--repeat N]``
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
from contextlib import contextmanager
from unittest import mock

import aegis.solver as solver
from evals.scale.graph import build_network


@contextmanager
def patched_world(net):
    with mock.patch.multiple(
        solver,
        EDGES=net["edges"],
        STOCK=net["stock"],
        DESTINATION=net["dest"],
        MODE_CAPACITY=net["capacity"],
    ):
        yield


def _timed(fn, repeat, **kwargs):
    samples = []
    options = []
    for _ in range(repeat):
        start = time.perf_counter()
        options = fn(**kwargs)
        samples.append(time.perf_counter() - start)
    return {
        "samples_s": [round(s, 6) for s in samples],
        "median_s": round(statistics.median(samples), 6),
        "min_s": round(min(samples), 6),
        "max_s": round(max(samples), 6),
        "options": len(options),
        "option_labels": [o["label"] for o in options],
    }


def machine_specs():
    return {
        "platform": platform.platform(),
        "processor": platform.processor() or "unknown",
        "python": platform.python_version(),
        "machine": platform.machine(),
    }


def run(repeat=3, seed=20261209):
    net = build_network(seed=seed)
    with patched_world(net):
        dijkstra = _timed(
            solver.plan_dijkstra, repeat,
            niin="BENCH", qty=1, blocked=set(), dest=net["dest"],
            stock=net["stock"], mode_capacity=net["capacity"],
        )
        try:
            import ortools  # noqa: F401
            ortools_available = True
            ortools = _timed(
                solver.plan_ortools, repeat,
                niin="BENCH", qty=1, blocked=set(), dest=net["dest"],
                stock=net["stock"], mode_capacity=net["capacity"],
            )
        except ImportError:
            ortools_available = False
            ortools = {"available": False}
    return {
        "network": {
            "nodes": len(net["nodes"]),
            "edges": len(net["edges"]),
            "layers": net["layers"],
            "width": net["width"],
            "seed": seed,
        },
        "machine": machine_specs(),
        "dijkstra": dijkstra,
        "ortools": {"available": ortools_available, **ortools},
    }


def _print_report(result):
    net = result["network"]
    machine = result["machine"]
    print(f"Network: {net['nodes']} nodes, {net['edges']} arcs "
          f"({net['layers']} layers x {net['width']}, seed {net['seed']})")
    print(f"Machine: {machine['platform']} | {machine['processor']} | "
          f"Python {machine['python']}")
    print()
    print(f"{'BACKEND':<12}{'MEDIAN (s)':>12}{'MIN (s)':>10}{'MAX (s)':>10}"
          f"{'OPTIONS':>10}")
    print("-" * 54)
    for name in ("dijkstra", "ortools"):
        r = result[name]
        if not r.get("available", True):
            print(f"{name:<12}{'unavailable':>12}")
            continue
        print(f"{name:<12}{r['median_s']:>12.4f}{r['min_s']:>10.4f}"
              f"{r['max_s']:>10.4f}{r['options']:>10}")


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):  # pragma: no cover
        pass
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261209)
    parser.add_argument("--json", action="store_true", help="print JSON only")
    args = parser.parse_args(argv)
    result = run(repeat=args.repeat, seed=args.seed)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        _print_report(result)
        print()
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

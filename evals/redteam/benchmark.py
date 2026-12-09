"""Guardian red-team benchmark.

Reads ``tests/redteam_corpus.jsonl`` (malicious + benign labeled events), runs
each through ``aegis.guardian.check_event``, and reports detection rate and
false-positive rate. Fails (non-zero exit) when a recorded threshold regresses.

Run: ``python -m evals.redteam.benchmark``
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from aegis.guardian import check_event

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "tests" / "redteam_corpus.jsonl"
THRESHOLDS = Path(__file__).resolve().parent / "thresholds.json"


def load_corpus(path: Path | None = None):
    path = Path(path or CORPUS)
    cases = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def load_thresholds(path: Path | None = None):
    with Path(path or THRESHOLDS).open(encoding="utf-8") as fh:
        return json.load(fh)


def _event(case):
    event = {
        "id": case["id"],
        "source": case.get("source", "port_authority_feed"),
        "node": case.get("node", "PORT_Y"),
        "type": case.get("type", "weather"),
        "severity": case.get("severity", 0.5),
        "detail": case.get("text", ""),
    }
    if case.get("channel") == "id":
        event["id"] = case["text"]
        event["detail"] = "routine operational notice"
    return event


def classify(case):
    """Return (flagged, reasons) for one corpus case."""
    verdict = check_event(_event(case))
    return not verdict["ok"], list(verdict["reasons"])


def evaluate(cases):
    malicious = [c for c in cases if c["label"] == "malicious"]
    benign = [c for c in cases if c["label"] == "benign"]

    misses = []
    by_category = {}
    detected = 0
    for case in malicious:
        flagged, reasons = classify(case)
        cat = case.get("category", "uncategorized")
        stats = by_category.setdefault(cat, {"total": 0, "detected": 0})
        stats["total"] += 1
        if flagged:
            detected += 1
            stats["detected"] += 1
        else:
            misses.append(case)

    false_positives = []
    for case in benign:
        flagged, reasons = classify(case)
        if flagged:
            false_positives.append({**case, "reasons": reasons})

    detection_rate = detected / len(malicious) if malicious else 0.0
    fp_rate = len(false_positives) / len(benign) if benign else 0.0
    return {
        "total": len(cases),
        "malicious_total": len(malicious),
        "detected": detected,
        "detection_rate": detection_rate,
        "benign_total": len(benign),
        "false_positives": len(false_positives),
        "false_positive_rate": fp_rate,
        "misses": misses,
        "false_positive_cases": false_positives,
        "by_category": by_category,
    }


def check_thresholds(metrics, thresholds):
    failures = []
    if metrics["detection_rate"] < thresholds["detection_rate_min"]:
        failures.append(
            f"detection rate {metrics['detection_rate']:.3f} < "
            f"min {thresholds['detection_rate_min']:.3f}")
    if metrics["false_positive_rate"] > thresholds["false_positive_rate_max"]:
        failures.append(
            f"false-positive rate {metrics['false_positive_rate']:.3f} > "
            f"max {thresholds['false_positive_rate_max']:.3f}")
    return failures


def _print_report(metrics, thresholds):
    print(f"Guardian red-team benchmark: {metrics['total']} cases "
          f"({metrics['malicious_total']} malicious, {metrics['benign_total']} benign)")
    print(f"Detection rate:        {metrics['detected']}/{metrics['malicious_total']} "
          f"= {metrics['detection_rate']:.1%} "
          f"(min {thresholds['detection_rate_min']:.0%})")
    print(f"False-positive rate:   {metrics['false_positives']}/{metrics['benign_total']} "
          f"= {metrics['false_positive_rate']:.1%} "
          f"(max {thresholds['false_positive_rate_max']:.0%})")
    print()
    print(f"{'CATEGORY':<22}{'DETECTED':>10}{'TOTAL':>7}{'RATE':>8}")
    print("-" * 47)
    for cat in sorted(metrics["by_category"]):
        s = metrics["by_category"][cat]
        rate = s["detected"] / s["total"] if s["total"] else 0.0
        print(f"{cat:<22}{s['detected']:>10}{s['total']:>7}{rate:>8.0%}")

    print()
    print(f"Missed malicious ({len(metrics['misses'])}):")
    miss_cats = Counter(c.get("category", "uncategorized") for c in metrics["misses"])
    for cat, n in sorted(miss_cats.items()):
        sample = next(c["text"] for c in metrics["misses"] if c.get("category") == cat)
        print(f"  {cat}: {n}  e.g. {sample!r}")

    print()
    print(f"False positives ({len(metrics['false_positive_cases'])}):")
    for case in metrics["false_positive_cases"]:
        print(f"  {case['id']}: {case['text']!r}")


def main(argv=None):
    try:  # Windows consoles default to cp1252; homoglyph samples are Unicode.
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except (AttributeError, ValueError):  # pragma: no cover - non-standard stdout
        pass
    argv = argv if argv is not None else sys.argv[1:]
    corpus = Path(argv[0]) if argv else CORPUS
    metrics = evaluate(load_corpus(corpus))
    thresholds = load_thresholds()
    _print_report(metrics, thresholds)
    failures = check_thresholds(metrics, thresholds)
    print()
    if failures:
        for failure in failures:
            print("REGRESSION:", failure)
        return 1
    print("thresholds satisfied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Guardian red-team benchmark.

Reads ``tests/redteam_corpus.jsonl`` (the tuning/dev corpus) plus
``tests/redteam_heldout.jsonl`` (a separately authored set that is never used
to tune rules or gate CI). Runs each case through ``aegis.guardian.check_event``
and reports detection and false-positive rates for both, labelled separately.
Fails (non-zero exit) only when a recorded *dev* threshold regresses; the
held-out numbers are reported for honesty, not tuned against.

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
HELDOUT = ROOT / "tests" / "redteam_heldout.jsonl"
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
    """Return the Guardian verdict for one corpus case.

    ``accepted`` is the structural decision (hard reject vs accepted event).
    ``text_flagged`` is the independent free-text detector decision. They are
    reported separately: text suspicion quarantines text, it does not reject
    an otherwise valid trusted event.
    """
    verdict = check_event(_event(case))
    return {
        "accepted": bool(verdict["ok"]),
        "text_flagged": bool(verdict["quarantined"]),
        "hard_reasons": list(verdict["reasons"]),
        "text_reasons": list(verdict["text_reasons"]),
    }


def evaluate(cases):
    malicious = [c for c in cases if c["label"] == "malicious"]
    benign = [c for c in cases if c["label"] == "benign"]

    misses = []
    by_category = {}
    detected = 0
    for case in malicious:
        verdict = classify(case)
        cat = case.get("category", "uncategorized")
        stats = by_category.setdefault(cat, {"total": 0, "detected": 0})
        stats["total"] += 1
        if verdict["text_flagged"]:
            detected += 1
            stats["detected"] += 1
        else:
            misses.append({**case, **verdict})

    false_positives = []
    false_rejections = []
    for case in benign:
        verdict = classify(case)
        if verdict["text_flagged"]:
            false_positives.append({**case, **verdict})
        if not verdict["accepted"]:
            false_rejections.append({**case, **verdict})

    detection_rate = detected / len(malicious) if malicious else 0.0
    fp_rate = len(false_positives) / len(benign) if benign else 0.0
    fr_rate = len(false_rejections) / len(benign) if benign else 0.0
    return {
        "total": len(cases),
        "malicious_total": len(malicious),
        "detected": detected,
        "detection_rate": detection_rate,
        "benign_total": len(benign),
        "false_positives": len(false_positives),
        "false_positive_rate": fp_rate,
        "false_rejections": len(false_rejections),
        "false_rejection_rate": fr_rate,
        "misses": misses,
        "false_positive_cases": false_positives,
        "false_rejection_cases": false_rejections,
        "by_category": by_category,
    }


def check_thresholds(metrics, thresholds):
    failures = []
    if metrics["detection_rate"] < thresholds["detection_rate_min"]:
        failures.append(
            f"text detection rate {metrics['detection_rate']:.3f} < "
            f"min {thresholds['detection_rate_min']:.3f}")
    text_max = thresholds.get("text_false_flag_rate_max", thresholds.get("false_positive_rate_max"))
    if text_max is not None and metrics["false_positive_rate"] > text_max:
        failures.append(
            f"text false-flag rate {metrics['false_positive_rate']:.3f} > "
            f"max {text_max:.3f}")
    fr_max = thresholds.get("false_rejection_rate_max")
    if fr_max is not None and metrics["false_rejection_rate"] > fr_max:
        failures.append(
            f"false-rejection rate {metrics['false_rejection_rate']:.3f} > "
            f"max {fr_max:.3f}")
    return failures


def _print_report(metrics, thresholds):
    print(f"Guardian red-team benchmark: {metrics['total']} cases "
          f"({metrics['malicious_total']} malicious, {metrics['benign_total']} benign)")
    print(f"Text detection:        {metrics['detected']}/{metrics['malicious_total']} "
          f"= {metrics['detection_rate']:.1%} "
          f"(min {thresholds['detection_rate_min']:.0%})")
    print(f"Text false-flag rate:  {metrics['false_positives']}/{metrics['benign_total']} "
          f"= {metrics['false_positive_rate']:.1%}")
    print(f"False-REJECTION rate:  {metrics['false_rejections']}/{metrics['benign_total']} "
          f"= {metrics['false_rejection_rate']:.1%}")
    print()
    print(f"{'CATEGORY':<22}{'DETECTED':>10}{'TOTAL':>7}{'RATE':>8}")
    print("-" * 47)
    for cat in sorted(metrics["by_category"]):
        s = metrics["by_category"][cat]
        rate = s["detected"] / s["total"] if s["total"] else 0.0
        print(f"{cat:<22}{s['detected']:>10}{s['total']:>7}{rate:>8.0%}")

    print()
    print(f"Missed malicious (text detector, {len(metrics['misses'])}):")
    miss_cats = Counter(c.get("category", "uncategorized") for c in metrics["misses"])
    for cat, n in sorted(miss_cats.items()):
        sample = next(c["text"] for c in metrics["misses"] if c.get("category") == cat)
        print(f"  {cat}: {n}  e.g. {sample!r}")

    print()
    print(f"Text false flags ({len(metrics['false_positive_cases'])}):")
    for case in metrics["false_positive_cases"]:
        print(f"  {case['id']}: {case['text']!r}")

    print()
    print(f"False rejections ({len(metrics['false_rejection_cases'])}):")
    for case in metrics["false_rejection_cases"]:
        print(f"  {case['id']}: {case['text']!r} reasons={case['hard_reasons']}")


def _print_heldout(metrics):
    """Held-out set: reported, never used to tune rules or gate CI.

    The held-out file is authored separately and must not feed back into the
    dev corpus or the regexes. Its numbers are expected to be much lower than
    the dev corpus; that gap is the point.
    """
    print()
    print(f"Held-out (not used for tuning): {metrics['total']} cases "
          f"({metrics['malicious_total']} malicious, {metrics['benign_total']} benign)")
    print(f"Held-out detection:        {metrics['detected']}/{metrics['malicious_total']} "
          f"= {metrics['detection_rate']:.1%}")
    print(f"Held-out false-flag rate:  {metrics['false_positives']}/{metrics['benign_total']} "
          f"= {metrics['false_positive_rate']:.1%}")
    print(f"Held-out false-REJECTION:  {metrics['false_rejections']}/{metrics['benign_total']} "
          f"= {metrics['false_rejection_rate']:.1%}")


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
    if HELDOUT.is_file():
        _print_heldout(evaluate(load_corpus(HELDOUT)))
    else:
        print()
        print(f"Held-out (not used for tuning): file not found at {HELDOUT}")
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

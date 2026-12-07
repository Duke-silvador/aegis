"""Robust/stochastic evaluation: Monte Carlo scenarios over delay and route risk.
Seeded/deterministic. Reports expected and worst-case (P90) hours and success probability.
This does NOT change hard constraints or orders; it only evaluates/ranks options."""
import random


def _percentile(values, p):
    if not values:
        return 0.0
    vals = sorted(values)
    k = (len(vals) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(vals) - 1)
    if f == c:
        return round(vals[f], 3)
    return round(vals[f] + (vals[c] - vals[f]) * (k - f), 3)


def evaluate_option(option, n=200, seed=42, delay_spread=0.5):
    """Simulate n scenarios. delay_spread=0.5 means up to +50% delay uniformly.
    Success means the route completes without a disruption event ( Bernoulli per scenario using option risk )."""
    rng = random.Random(seed)
    base_hours = float(option.get("hours", 0))
    risk = min(1.0, max(0.0, float(option.get("risk", 0))))
    hours_samples = []
    successes = 0
    for _ in range(n):
        delay_mult = 1.0 + rng.uniform(0.0, delay_spread)
        hours_samples.append(base_hours * delay_mult)
        # risk is aggregate probability of route disruption/failure
        if rng.random() >= risk:
            successes += 1
    return {
        "expected_hours": round(sum(hours_samples) / len(hours_samples), 3),
        "p90_hours": _percentile(hours_samples, 90),
        "success_probability": round(successes / n, 4),
        "scenarios": n,
    }


def rank_options(options, n=200, seed=42, delay_spread=0.5):
    """Annotate options with robust stats and sort by success desc, then p90 asc, then cost asc."""
    out = []
    for i, opt in enumerate(options):
        stats = evaluate_option(opt, n=n, seed=seed + i, delay_spread=delay_spread)
        out.append({**opt, "robust": stats})
    out.sort(key=lambda o: (-o["robust"]["success_probability"], o["robust"]["p90_hours"], o.get("cost_k", 0)))
    return out

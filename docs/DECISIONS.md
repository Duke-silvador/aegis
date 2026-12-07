# Decisions
1. Synthetic data only (real military data is classified).
2. Hard constraints (restricted zones, blocked nodes) are removed from the graph, not penalized.
3. Simulator re-checks solver output independently (defense in depth).
4. Human approval is the only code path that records an approved order.
5. Stdlib-only core so it runs anywhere; heavy tech added as optional modules.

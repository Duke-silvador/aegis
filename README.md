# AEGIS-LOG
Autonomous Contested-Logistics & Supply Chain Resilience multi-agent **prototype**.
**All data is synthetic/fictional. Not a real military system.**

Pipeline: Guardian -> Threat Monitor -> Impact Analyst (NSN/BOM) -> Optimizer (hard-constraint routing) -> Simulator -> Human approval -> Audit log.

Principles: solver does the math; LLM agents never change orders; a human approves every action; every step is hash-chained in the audit log.

    # Windows / Linux (use `python` or `python3` depending on your system)
    python -m unittest discover -s tests -t .
    python main.py            # interactive approval
    python main.py --auto-wait

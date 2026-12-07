"""CLI demo: python main.py   (interactive approval) | python main.py --auto-wait"""
import sys
from aegis.orchestrator import run

def cli_approver(ship, opts):
    print(f"\n=== {ship}: chaguo {len(opts)} zilizothibitishwa ===")
    for i, o in enumerate(opts):
        print(f" [{i}] {o['label']:9} {o['warehouse']} -> {' > '.join(o['path'])} | {o['hours']}h | ${o['cost_k']}k | risk {o['risk']}")
    if not opts: return None
    a = input("Idhinisha namba (au Enter kuruka): ").strip()
    return int(a) if a.isdigit() and int(a) < len(opts) else None

if __name__ == "__main__":
    res = run(approver=None if "--auto-wait" in sys.argv else cli_approver)
    print("\nVitisho vilivyokubaliwa:", [d["id"] for d in res["disruptions"]])
    rej = [e["data"]["event"] for e in res["audit"].entries if e["action"] == "REJECTED"]
    print("Matukio yaliyokataliwa na Guardian:", rej)
    print("Audit chain valid:", res["audit"].verify())
    res["audit"].dump("audit.jsonl")

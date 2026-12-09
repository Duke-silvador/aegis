"""CLI demo: python main.py   (interactive two-person approval) | python main.py --auto-wait"""
import sys

from aegis.approvals import ApprovalError
from aegis.orchestrator import run


def cli_approver(ship, opts, gate):
    print(f"\n=== {ship}: chaguo {len(opts)} zilizothibitishwa ===")
    for i, o in enumerate(opts):
        print(f" [{i}] {o['label']:9} {o['warehouse']} -> {' > '.join(o['path'])} | {o['hours']}h | ${o['cost_k']}k | risk {o['risk']}")
    if not opts:
        return None
    a = input("Idhinisha namba (au Enter kuruka): ").strip()
    if not (a.isdigit() and int(a) < len(opts)):
        return None
    actor = input("Jina lako (approver 1): ").strip()
    try:
        res = gate.approve(ship, int(a), opts, actor, "approver")
    except ApprovalError as e:
        print("Imekataliwa:", e.detail)
        return None
    print("Hali:", res["status"])
    if res["status"] != "pending_second_approval":
        return res
    b = input("Approver 2: idhinisha namba (au Enter kuruka): ").strip()
    if not (b.isdigit() and int(b) < len(opts)):
        return None
    actor2 = input("Jina la approver 2: ").strip()
    try:
        res = gate.approve(ship, int(b), opts, actor2, "approver")
    except ApprovalError as e:
        print("Imekataliwa:", e.detail)
        return None
    print("Hali:", res["status"])
    return res


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    res = run(approver=None if "--auto-wait" in argv else cli_approver)
    print("\nVitisho vilivyokubaliwa:", [d["id"] for d in res["disruptions"]])
    rej = [e["data"]["event"] for e in res["audit"].entries if e["action"] == "REJECTED"]
    print("Matukio yaliyokataliwa na Guardian:", rej)
    print("Audit chain valid:", res["audit"].verify())
    res["audit"].dump("audit.jsonl")
    return res


if __name__ == "__main__":
    main()

"""Hash-chained audit log: any edit to history breaks verification.
Each record carries a synthetic classification label (default UNCLASSIFIED-SYNTHETIC)."""
import hashlib, json, time

def _h(b): return hashlib.sha256(json.dumps(b, sort_keys=True, default=str).encode()).hexdigest()

class AuditLog:
    def __init__(self): self.entries = []
    def record(self, agent, action, data, classification="UNCLASSIFIED-SYNTHETIC"):
        prev = self.entries[-1]["hash"] if self.entries else "GENESIS"
        body = {"ts": round(time.time(), 3), "agent": agent, "action": action, "data": data,
                "classification": classification, "prev": prev}
        body["hash"] = _h(body)
        self.entries.append(body)
    def verify(self):
        prev = "GENESIS"
        for e in self.entries:
            if e["prev"] != prev or e["hash"] != _h({k: v for k, v in e.items() if k != "hash"}): return False
            prev = e["hash"]
        return True
    def dump(self, path):
        with open(path, "w") as f:
            for e in self.entries: f.write(json.dumps(e, default=str) + "\n")

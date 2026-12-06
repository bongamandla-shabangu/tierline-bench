"""Score a submission against the answer key.

    python -m tierbench.score data/seed7 submission.csv

submission.csv columns: SupplierAccount, RebateType (VOLUME|GROWTH|PROMO), Shortfall (rand still owed).
Rows you leave out count as a shortfall of 0.

Metrics:
  recall / precision   on leakage lines (shortfall above R100)
  recovered            planted rands you claimed correctly, capped at the truth per line
  over-claimed         rands claimed above the truth: what a supplier would reject, and what
                       damages the relationship. Lower is better; a good tool keeps it near 0.
"""
import csv, sys

THRESH = 100.0


def load(path, key_cols=("SupplierAccount", "RebateType"), val="Shortfall"):
    with open(path, newline="") as f:
        return {(r[key_cols[0]], r[key_cols[1]].upper()): float(r[val] or 0) for r in csv.DictReader(f)}


def score(data_dir, sub_path):
    truth = load(f"{data_dir}/truth/truth.csv")
    pred = load(sub_path)
    keys = set(truth) | set(pred)
    tp = fp = fn = 0
    recovered = over = 0.0
    for k in keys:
        t, p = truth.get(k, 0.0), pred.get(k, 0.0)
        if t > THRESH and p > THRESH: tp += 1
        elif p > THRESH: fp += 1
        elif t > THRESH: fn += 1
        if p > 0:
            recovered += min(max(t, 0), p)
            over += max(p - max(t, 0), 0)
    total = sum(v for v in truth.values() if v > 0)
    return {"leak_lines": tp + fn, "found": tp, "false_claims": fp, "missed": fn,
            "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0,
            "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
            "planted_rands": round(total, 2), "recovered_rands": round(recovered, 2),
            "recovered_pct": round(100 * recovered / total, 1) if total else 100.0,
            "over_claimed_rands": round(over, 2)}


if __name__ == "__main__":
    r = score(sys.argv[1], sys.argv[2])
    for k, v in r.items():
        print(f"{k:20s} {v}")

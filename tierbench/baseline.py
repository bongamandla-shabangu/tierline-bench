"""The spreadsheet baseline: how a busy analyst typically checks rebates in Excel.

    python -m tierbench.baseline data/seed7 baseline.csv

It is given the agreement terms already typed up (data/.../truth/agreements.json),
which is generous, then makes the usual spreadsheet shortcuts:
  - drops purchase lines with no ItemCode (sundry lines)
  - qualifies items by ItemGroup only, ignoring excluded SKUs
  - checks the volume rebate only; growth and promo rebates are not tracked
  - reads each credit note's Reference to decide which rebate it pays; anything
    vague ("Annual rebate", "Rebate settlement") is booked against volume
"""
import csv, json, sys
from collections import defaultdict
from .rebates import volume_rebate


def run(data_dir, out):
    ag = json.load(open(f"{data_dir}/truth/agreements.json"))
    group = {r["ItemCode"]: r["ItemGroup"] for r in csv.DictReader(open(f"{data_dir}/export/items.csv"))}
    spend = defaultdict(float)
    for r in csv.DictReader(open(f"{data_dir}/export/purchases.csv")):
        a = ag.get(r["SupplierAccount"])
        if not a or not r["ItemCode"] or not ("2025-03-01" <= r["DocDate"] <= "2026-02-28"):
            continue
        if group.get(r["ItemCode"]) in a["eligible_categories"]:
            spend[r["SupplierAccount"]] += float(r["LineTotalExcl"])
    received = defaultdict(float)
    for r in csv.DictReader(open(f"{data_dir}/export/credit_notes.csv")):
        ref = r["Reference"].upper()
        if "GRO" in ref or "PRO" in ref:
            continue  # growth/promo credit notes are not volume
        received[r["SupplierAccount"]] += float(r["AmountExcl"])
    with open(out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["SupplierAccount", "RebateType", "Shortfall"])
        for acc, a in ag.items():
            short = round(volume_rebate(spend[acc], a["tiers"]) - received[acc], 2)
            w.writerow([acc, "VOLUME", max(short, 0)])


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2])
    print("wrote", sys.argv[2])

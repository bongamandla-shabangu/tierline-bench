"""Generate a synthetic distributor rebate dataset with planted leakage.

    python -m tierbench.generate --seed 7 --out data/seed7

Writes two folders:
  <out>/export/  what a distributor would hand over (messy, like a real Sage/Syspro export)
      items.csv, purchases.csv, credit_notes.csv, agreements/<supplier>.txt
  <out>/truth/   the answer key, never shown to a solver
      truth.csv, agreements.json, item_map.csv, manifest.json

All names, codes and figures are invented. Column layouts are "Evolution-style"
(an assumption, not Sage's documented export format).
"""
import argparse, csv, json, os, random
from datetime import date, timedelta
from .rebates import volume_rebate, growth_rebate, promo_rebate, tier_rate

YEAR_START = date(2025, 3, 1)       # rebate year: Mar 2025 - Feb 2026
PRIOR_START = date(2024, 3, 1)      # prior year, for growth rebates
CATEGORIES = ["Beverages", "Snacks", "Household", "Personal care", "Canned foods", "Dairy"]
SUPPLIER_NAMES = ["Kestrel Foods", "Umzimvubu Beverages", "Northcliff Household", "Baobab Brands",
                  "Silverleaf Personal Care", "Karoo Canning Co", "Marula Dairy", "Fynbos Snacks"]
NAME_VARIANTS = [lambda n: n + " (Pty) Ltd", lambda n: n.upper(), lambda n: n, lambda n: n.split()[0]]
LEAKS = ["WRONG_TIER", "EXCLUDED_SKUS", "GROWTH_UNPAID", "PROMO_SHORT", "NONE"]
PRODUCT_WORDS = {
    "Beverages": ["Cola", "Orange Crush", "Ginger Beer", "Iced Tea", "Mineral Water"],
    "Snacks": ["Salt & Vinegar Chips", "Peanuts", "Biltong Bites", "Corn Puffs", "Rusks"],
    "Household": ["Dish Liquid", "Bleach", "Floor Polish", "Laundry Powder", "Fabric Softener"],
    "Personal care": ["Body Lotion", "Toothpaste", "Bath Soap", "Roll-on", "Shampoo"],
    "Canned foods": ["Baked Beans", "Pilchards", "Chakalaka", "Peaches", "Sweetcorn"],
    "Dairy": ["Long-life Milk", "Custard", "Cheddar", "Amasi", "Butter"],
}
PACKS = ["6x330ml", "12x500ml", "24x125g", "6x1L", "10x2kg", "48x40g", "12x410g"]


def month_starts(start):
    return [date(start.year + (start.month - 1 + i) // 12, (start.month - 1 + i) % 12 + 1, 1) for i in range(12)]


def build(seed, n_suppliers=5):
    rng = random.Random(seed)
    suppliers = []
    names = rng.sample(SUPPLIER_NAMES, n_suppliers)
    leak_plan = LEAKS[:]
    rng.shuffle(leak_plan)
    for i, name in enumerate(names):
        prefix = "".join(w[0] for w in name.split())[:2].upper() + chr(65 + i)
        cats = rng.sample(CATEGORIES, 2)
        suppliers.append({"account": f"SUP{100 + i}", "name": name, "prefix": prefix, "categories": cats,
                          "leak": leak_plan[i % len(leak_plan)]})

    # Items: distributor code, description, category, supplier, supplier SKU (alt code only sometimes)
    items, item_map = [], []
    used_skus = set()
    for s in suppliers:
        n = rng.randint(30, 55)
        for j in range(n):
            cat = rng.choice(s["categories"] + ([rng.choice(CATEGORIES)] if rng.random() < 0.15 else []))
            word = rng.choice(PRODUCT_WORDS[cat])
            pack = rng.choice(PACKS)
            dc = f"DC{len(items) + 1:05d}"
            ssku = f"{s['prefix']}-{rng.randint(1000, 9999)}"
            while ssku in used_skus:  # supplier SKUs are unique, as in real catalogues
                ssku = f"{s['prefix']}-{rng.randint(1000, 9999)}"
            used_skus.add(ssku)
            launched = YEAR_START + timedelta(days=rng.randint(60, 240)) if rng.random() < 0.12 else None
            it = {"code": dc, "desc": f"{s['name'].split()[0]} {word} {pack}", "category": cat,
                  "supplier": s["account"], "ssku": ssku, "price": round(rng.uniform(40, 650), 2),
                  "launched": launched}
            items.append(it)
            item_map.append({"ItemCode": dc, "SupplierAccount": s["account"], "SupplierSKU": ssku})

    # Agreements
    agreements = {}
    for s in suppliers:
        mine = [it for it in items if it["supplier"] == s["account"]]
        excluded = [it["ssku"] for it in rng.sample(mine, k=min(3, len(mine))) ]
        promo_items = [it for it in mine if it["ssku"] not in excluded][:3]
        agreements[s["account"]] = {
            "supplier": s["account"], "period": [YEAR_START.isoformat(), "2026-02-28"],
            "eligible_categories": s["categories"], "excluded_skus": excluded,
            "tiers": None,  # filled after spend is known
            "growth": {"min_growth_pct": 5, "rate_pct": 0.5} if rng.random() < 0.7 or s["leak"] == "GROWTH_UNPAID" else None,
            "promo": {"skus": [p["ssku"] for p in promo_items], "per_unit": round(rng.uniform(3, 12), 2),
                      "months": [m.isoformat()[:7] for m in rng.sample(month_starts(YEAR_START), 2)]}
                     if rng.random() < 0.6 or s["leak"] == "PROMO_SHORT" else None,
        }

    # Purchases for prior year and rebate year
    purchases = []
    inv = 50000
    by_code = {it["code"]: it for it in items}
    for s in suppliers:
        mine = [it for it in items if it["supplier"] == s["account"]]
        base_growth = rng.uniform(0.98, 1.20)
        for start, mult in ((PRIOR_START, 1.0), (YEAR_START, base_growth)):
            for m in month_starts(start):
                for _ in range(rng.randint(6, 12)):
                    inv += 1
                    d = m + timedelta(days=rng.randint(0, 27))
                    for it in rng.sample(mine, k=rng.randint(3, 8)):
                        if it["launched"] and d < it["launched"]:
                            continue
                        qty = max(1, int(rng.gauss(60, 25) * mult))
                        purchases.append({"inv": f"GRV{inv}", "date": d, "supplier": s["account"],
                                          "code": it["code"], "qty": qty, "price": it["price"]})

    # Ground truth per supplier
    def in_year(p, start):
        end = date(start.year + 1, start.month, 1)
        return start <= p["date"] < end

    def eligible(it, ag):
        return it["category"] in ag["eligible_categories"] and it["ssku"] not in ag["excluded_skus"]

    truth, credit_notes = [], []
    cn = 9000
    for s in suppliers:
        ag = agreements[s["account"]]
        lines = [p for p in purchases if p["supplier"] == s["account"]]
        cur = [p for p in lines if in_year(p, YEAR_START) and eligible(by_code[p["code"]], ag)]
        pri = [p for p in lines if in_year(p, PRIOR_START) and eligible(by_code[p["code"]], ag)]
        spend = round(sum(p["qty"] * p["price"] for p in cur), 2)
        prior = round(sum(p["qty"] * p["price"] for p in pri), 2)
        # tiers scaled so the true spend lands in a middle-upper tier
        f = rng.choice([0.85, 0.95, 1.1])
        ag["tiers"] = [[0, 0.0], [round(spend * 0.5 * f, -4), 0.75], [round(spend * 0.8 * f, -4), 1.25],
                       [round(spend * 0.95 * f, -4), 1.75], [round(spend * 1.3 * f, -4), 2.5]]
        due = {"VOLUME": volume_rebate(spend, ag["tiers"])}
        if ag["growth"]:
            due["GROWTH"] = growth_rebate(spend, prior, ag["growth"]["min_growth_pct"], ag["growth"]["rate_pct"])
        if ag["promo"]:
            promo_codes = {it["code"] for it in items if it["ssku"] in ag["promo"]["skus"]}
            units = sum(p["qty"] for p in cur if p["code"] in promo_codes and p["date"].isoformat()[:7] in ag["promo"]["months"])
            due["PROMO"] = promo_rebate(units, ag["promo"]["per_unit"])

        paid = dict(due)
        cause = {k: "NONE" for k in due}
        leak = s["leak"]
        if leak == "WRONG_TIER":
            rates = [t[1] for t in ag["tiers"]]
            r = tier_rate(spend, ag["tiers"])
            lower = max([x for x in rates if x < r] or [0.0])
            paid["VOLUME"] = round(spend * lower / 100, 2); cause["VOLUME"] = "WRONG_TIER"
        elif leak == "EXCLUDED_SKUS":
            new = [p for p in cur if by_code[p["code"]]["launched"]] or rng.sample(cur, k=max(1, len(cur) // 7))
            base = spend - sum(p["qty"] * p["price"] for p in new)
            paid["VOLUME"] = volume_rebate(base, ag["tiers"]); cause["VOLUME"] = "EXCLUDED_SKUS"
        elif leak == "GROWTH_UNPAID" and due.get("GROWTH", 0) > 0:
            paid["GROWTH"] = 0.0; cause["GROWTH"] = "GROWTH_UNPAID"
        elif leak == "PROMO_SHORT" and due.get("PROMO", 0) > 0:
            paid["PROMO"] = round(due["PROMO"] * rng.uniform(0.4, 0.7), 2); cause["PROMO"] = "PROMO_SHORT"

        for k in due:
            truth.append({"SupplierAccount": s["account"], "RebateType": k, "Due": due[k], "Received": paid[k],
                          "Shortfall": round(due[k] - paid[k], 2), "Cause": cause[k]})
            if paid[k] > 0:  # some credit notes land after year end; they still belong to the year
                cn += 1
                d = date(2026, rng.choice([3, 4, 5]), rng.randint(1, 28))
                ref = rng.choice([f"Rebate {k.title()} FY25/26", f"{k[:3]} REB 2025-26", "Annual rebate", "Rebate settlement"])
                credit_notes.append({"no": f"CN{cn}", "date": d, "supplier": s["account"], "ref": ref, "amount": paid[k]})
        s["spend"], s["prior"] = spend, prior
    return suppliers, items, item_map, agreements, purchases, credit_notes, truth


def agreement_text(s, ag, rng):
    t = ag["tiers"]
    tier_lines = "\n".join(f"  - from R{t[i][0]:,.0f}{(' to R' + format(t[i+1][0]-1, ',.0f')) if i + 1 < len(t) else ' and above'}: {t[i][1]}%"
                           for i in range(1, len(t)))
    opener = rng.choice(["COMMERCIAL TERMS LETTER", "Supplier Trading Agreement - Rebate Schedule", "Annual Rebate Agreement"])
    txt = [f"{opener}\n{s['name']} (Pty) Ltd (\"the Supplier\") and the Distributor",
           f"Period: 1 March 2025 to 28 February 2026.\n",
           f"1. Volume rebate. On net purchases of products in the {' and '.join(ag['eligible_categories'])} ranges, "
           f"the Supplier pays a retrospective rebate. Once a band is reached, its rate applies to all qualifying purchases in the period:\n{tier_lines}",
           f"   The following lines do not qualify: {', '.join(ag['excluded_skus'])}. New lines listed during the period qualify from listing."]
    n = 2
    if ag["growth"]:
        txt.append(f"\n{n}. Growth incentive. If qualifying purchases exceed the previous year's by at least "
                   f"{ag['growth']['min_growth_pct']}%, an additional {ag['growth']['rate_pct']}% is paid on all qualifying purchases."); n += 1
    if ag["promo"]:
        months = " and ".join(date.fromisoformat(m + "-01").strftime("%B %Y") for m in ag["promo"]["months"])
        txt.append(f"\n{n}. Promotional support. R{ag['promo']['per_unit']:.2f} per case on {', '.join(ag['promo']['skus'])} purchased in {months}."); n += 1
    txt.append(f"\n{n}. Settlement. Rebates are settled by credit note within 90 days of period end.")
    return "\n".join(txt) + "\n"


def write(out, seed):
    rng = random.Random(seed + 1)
    suppliers, items, item_map, agreements, purchases, credit_notes, truth = build(seed)
    ex, tr = os.path.join(out, "export"), os.path.join(out, "truth")
    os.makedirs(os.path.join(ex, "agreements"), exist_ok=True); os.makedirs(tr, exist_ok=True)
    sup = {s["account"]: s for s in suppliers}
    by_code = {it["code"]: it for it in items}

    with open(os.path.join(ex, "items.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["ItemCode", "Description", "ItemGroup", "PreferredSupplier", "AltCode"])
        for it in items:  # supplier SKU only recorded for ~70% of items, as in real masters
            w.writerow([it["code"], it["desc"], it["category"], it["supplier"], it["ssku"] if rng.random() < 0.7 else ""])
    with open(os.path.join(ex, "purchases.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["DocNo", "DocDate", "SupplierAccount", "SupplierName", "ItemCode", "Description", "Qty", "UnitPriceExcl", "LineTotalExcl"])
        for p in sorted(purchases, key=lambda x: (x["date"], x["inv"])):
            it = by_code[p["code"]]
            name = rng.choice(NAME_VARIANTS)(sup[p["supplier"]]["name"])
            code, desc = p["code"], it["desc"]
            if rng.random() < 0.15:  # sundry lines: code missing, supplier SKU typed into the description
                code, desc = "", f"{it['ssku'].replace('-', rng.choice(['', ' ', '-']))} {it['desc'].split(' ', 1)[1].lower()}"
            w.writerow([p["inv"], p["date"].isoformat(), p["supplier"], name, code, desc, p["qty"], f"{p['price']:.2f}", f"{p['qty'] * p['price']:.2f}"])
    with open(os.path.join(ex, "credit_notes.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["DocNo", "DocDate", "SupplierAccount", "Reference", "AmountExcl"])
        for c in credit_notes:
            w.writerow([c["no"], c["date"].isoformat(), c["supplier"], c["ref"], f"{c['amount']:.2f}"])
    for s in suppliers:
        with open(os.path.join(ex, "agreements", f"{s['account']}.txt"), "w") as f:
            f.write(agreement_text(s, agreements[s["account"]], rng))

    with open(os.path.join(tr, "truth.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["SupplierAccount", "RebateType", "Due", "Received", "Shortfall", "Cause"])
        w.writeheader(); w.writerows(truth)
    with open(os.path.join(tr, "item_map.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["ItemCode", "SupplierAccount", "SupplierSKU"]); w.writeheader(); w.writerows(item_map)
    with open(os.path.join(tr, "agreements.json"), "w") as f:
        json.dump(agreements, f, indent=2)
    with open(os.path.join(tr, "manifest.json"), "w") as f:
        json.dump({"seed": seed, "suppliers": len(suppliers), "items": len(items), "purchase_lines": len(purchases),
                   "total_shortfall": round(sum(t["Shortfall"] for t in truth), 2),
                   "planted": {s["account"]: s["leak"] for s in suppliers}}, f, indent=2)
    return truth


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="data/seed7")
    a = ap.parse_args()
    truth = write(a.out, a.seed)
    print(f"wrote {a.out}: {len(truth)} rebate lines, planted shortfall R{sum(t['Shortfall'] for t in truth):,.2f}")


if __name__ == "__main__":
    main()

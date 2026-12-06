# tierbench: a benchmark for supplier-rebate leakage

Distributors earn rebates from suppliers: volume tiers, growth incentives and promotional support. Some of that money is never paid, and nobody notices, because the check lives in a spreadsheet.

**tierbench** generates realistic, messy distributor data with leakage planted at known places. It scores any method that tries to find it, so "we find more rebate money" becomes a number you can check.

All data is synthetic. No real company, person or transaction is used.

## What a dataset contains

```
data/seed7/
  export/                  what a distributor would hand over
    items.csv              item master; the supplier's own SKU is recorded for only ~70% of items
    purchases.csv          two years of purchase lines; ~15% have no item code, with the
                           supplier SKU typed into the description; supplier names vary
    credit_notes.csv       rebates actually received; references are often vague
                           ("Annual rebate"), and some land months after year end
    agreements/SUP1xx.txt  each supplier's rebate terms, written as prose
  truth/                   the answer key: never give it to a method under test
    truth.csv              per supplier and rebate type: due, received, shortfall, cause
    agreements.json        the agreements as structured terms
    item_map.csv           distributor item code to supplier SKU
    manifest.json          seed, sizes, planted leakage
```

Column layouts are modelled on a Sage 200 Evolution style export. This is an assumption, not Sage's documented format.

## What makes it hard

1. **Entity resolution.** Agreements name the *supplier's* SKUs, while purchases use the *distributor's* codes. A third of the item master has no mapping, and some lines carry only a typed description.
2. **Terms in prose.** Retrospective tiers, exclusions, "new lines qualify from listing", growth thresholds against last year, and promo months must all be read from text.
3. **Credit-note attribution.** Payments arrive with vague references, after year end, and must be matched to the rebate they settle.
4. **The tier cliff.** Under retrospective tiers, a small miscount of qualifying spend can drop a whole band.

## Planted leakage types

| Cause | What happened |
|---|---|
| `WRONG_TIER` | Supplier paid one band below the band reached |
| `EXCLUDED_SKUS` | Supplier left out lines that qualified, such as products launched mid-year |
| `GROWTH_UNPAID` | Growth threshold met, growth rebate never paid |
| `PROMO_SHORT` | Promotional support paid on only part of the qualifying units |
| `NONE` | Paid in full. Claiming here is a false claim |

## Run it

Run these from the repository's top folder (the one containing `README.md`), not from inside `tierbench/`. Running `python generate.py` directly fails with an import error.
```bash
python -m tierbench.generate --seed 7 --out data/seed7
python -m tierbench.baseline data/seed7 baseline.csv     # the spreadsheet method
python -m tierbench.score data/seed7 baseline.csv
```

A submission is a CSV with `SupplierAccount, RebateType, Shortfall`. Python 3.9+, standard library only.

## Scoring

- **recall / precision** on leakage lines (shortfall above R100)
- **recovered_pct**: the share of planted rands claimed correctly (each line capped at the truth)
- **over_claimed_rands**: rands claimed above the truth. Suppliers reject these, and they damage the relationship, so a good method keeps this near zero, not just recall high.

## Baseline: the spreadsheet method

`tierbench.baseline` is given the agreement terms already typed up, which is generous. It then takes the usual shortcuts:
- it drops lines with no item code
- it qualifies items by item group, ignoring exclusions
- it checks only the volume rebate
- it books vague credit notes against volume

| Seed | Leak lines found | Planted shortfall | Recovered | Over-claimed |
|---|---|---|---|---|
| 7 | 0 of 4 | R125,955.23 | 0.0% | R0 |
| 11 | 1 of 4 | R100,488.70 | 32.3% | R0 |
| 23 | 0 of 4 | R116,358.75 | 0.0% | R0 |
| 42 | 1 of 4 | R133,914.03 | 36.8% | R0 |
| 99 | 0 of 3 | R70,441.79 | 0.0% | R0 |

The baseline is safe, with no false claims, but blind. It misses growth and promo leakage entirely, and loses wrong-tier cases when vague credit notes are booked against volume.

## Results on 20 unseen datasets (seeds 100-119)

| Method | Leak lines found | False claims | Planted rands recovered | Over-claimed |
|---|---|---|---|---|
| Spreadsheet baseline | 16 of 74 | 1 | 21.4% | R9,954 |
| Tierline engine v0.1, automatic claims only | 59 of 74 | **0** | **89.3%** | **R0** |
| Tierline engine v0.1, claims plus items flagged for review | 73 of 74 | 8 if every review item were claimed blindly | 94.3% | R124,685 if claimed blindly |

The engine claims only what it can prove. It sends ambiguous cases to a person, explaining both possible readings: for example, a vague credit note that fits a growth rebate and a tier shortfall equally well. The last row shows why that review step matters.

Reproduce: `python -m tierbench.generate --seed N`, run your method, `python -m tierbench.score`. The engine itself is not open source.

## Status

v0.1.1, December 2026. Supplier SKUs are now unique within a dataset (v0.1.0 could repeat one).

MIT licence.

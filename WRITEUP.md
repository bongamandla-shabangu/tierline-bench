# How tiered rebates slip, and how often a spreadsheet catches it

*A test on synthetic distributor data, December 2026*

Distributors earn rebates from their suppliers: a percentage once purchases pass a band, a growth incentive for beating last year, a few rand a case during a promotion. These rebates often decide whether a product line makes money. They are also easy to lose. Nobody notices a rebate that was never paid, because nothing in the ledger says it was due.

I built **tierbench**, an open benchmark, to measure how much of that money a typical check finds. Every dataset hides leakage at known places, so any method can be scored against the answer key.

## Why rebates leak

Four patterns, all common:

1. **Wrong band.** Tiers are usually retrospective: once a band is reached, its rate applies to *all* qualifying purchases. If the supplier's count of your purchases falls just short of a threshold, the whole rebate drops a band.
2. **Missed products.** Products listed during the year usually qualify, but they are easy to leave out of the supplier's calculation, and leaving them out can also drop the band.
3. **Unpaid growth incentive.** You beat last year by enough, but the extra percentage never arrives, and nobody is tracking it.
4. **Short promotional support.** R8 a case was agreed on three products for two months; a credit note arrives for about half the cases.

The data makes this harder than it sounds:

- **Different product codes.** Agreements name the supplier's codes, while your purchases use yours.
- **Sundry lines.** Some lines have no item code at all, just a description.
- **Vague credit notes.** References like "Annual rebate" don't say which rebate they pay.
- **Limits in the accounting system.** On Sage 200 Evolution, a Sage partner notes that the system allows only one discount type per supplier, so tiered and growth rebates often end up tracked in spreadsheets.

## The test

Each tierbench dataset is a fictional distributor with five suppliers, two years of purchases (about 5,000 lines), an item list, credit notes and rebate agreements written as prose. The data is messy in realistic ways:

- about 30% of items have no supplier code recorded
- about 15% of purchase lines have no item code
- supplier names are spelled several ways
- credit notes are vague and often arrive months after year end

Leakage is planted in four of the five suppliers.

Two methods were scored on 20 datasets:

- **The spreadsheet method:** what a busy analyst typically does. It is handed the agreement terms already typed up, which is generous. Then it drops lines without item codes, ignores exclusions, checks only the volume rebate, and books vague credit notes against volume.
- **Tierline's matching engine (v0.1):**
  - **Reading:** it reads the agreements and matches every line to a product, by code, by the supplier's code in the description, or by description plus exact unit price.
  - **Allocating:** it tests every possible way to allocate vague credit notes to the rebates they pay.
  - **Claiming:** it claims only what it can prove.

## Results

| Method | Leaks found | False claims | Planted money recovered | Over-claimed |
|---|---|---|---|---|
| Spreadsheet method | 16 of 74 | 1 | 21.4% | R9,954 |
| Tierline engine, automatic claims | 59 of 74 | 0 | 89.3% | R0 |

The spreadsheet method isn't careless; it is blind. It never checks growth or promotional rebates. It loses wrong-band cases whenever a vague credit note is booked against the wrong rebate.

The engine's "zero false claims" is deliberate. When the records allow two readings, it sends the case to a person with both explanations. For example, a credit note that fits a growth incentive and a band shortfall equally well. Claiming those blindly would have over-claimed R124,685 across the 20 datasets. A wrong claim costs more than a missed one, because it damages a supplier relationship.

## What this does not show

The data is synthetic, built on assumptions I state in the repository, including the export layout. It shows that the method works. It does not show how much real South African distributors lose. Only real scans can show that, which is the next step.

## Try it

The benchmark is open source: [github.com/[your-account]/tierbench]. Generate a dataset, run your own method, and score it. If you beat 89% with no false claims, I'd like to hear how.

If you run finance at a distributor on Sage 200 Evolution or Syspro and want to know whether your top five rebate suppliers paid in full, I'm offering a free scan on one rebate year. It takes about an hour of your team's time, works under NDA, and no supplier is contacted.

*Bongamandla Shabangu is building Tierline, a rebate recovery project. BIS (Information Science), University of Pretoria. [LinkedIn](https://www.linkedin.com/in/bongamandla-shabangu-03958b375/)*

---

**Sources:** AS2 Accounting on Sage 200 Evolution discount types, via Netcash (netcash.co.za/?p=3469). All other figures come from tierbench v0.1.1, seeds 100-119.

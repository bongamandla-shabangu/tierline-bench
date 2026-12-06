"""Rebate arithmetic shared by the generator (ground truth) and solvers."""

def tier_rate(spend, tiers):
    """Retrospective tiers: the rate of the highest tier reached applies to ALL eligible spend.
    tiers: list of [threshold_rand, rate_percent], ascending."""
    rate = 0.0
    for threshold, pct in tiers:
        if spend >= threshold:
            rate = pct
    return rate

def volume_rebate(spend, tiers):
    return round(spend * tier_rate(spend, tiers) / 100.0, 2)

def growth_rebate(spend, prior_spend, min_growth_pct, rate_pct):
    if prior_spend <= 0:
        return 0.0
    growth = (spend - prior_spend) / prior_spend * 100.0
    return round(spend * rate_pct / 100.0, 2) if growth >= min_growth_pct else 0.0

def promo_rebate(units, per_unit):
    return round(units * per_unit, 2)

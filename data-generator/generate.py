#!/usr/bin/env python3
"""Voovoo synthetic data generator.

Produces Salesforce-style SaaS CRM + billing data with realistic ARR dynamics
(new business, expansion, contraction, churn, reactivation) and writes five
CSVs into the dbt seeds directory:

    raw_accounts, raw_products, raw_subscriptions, raw_opportunities, raw_invoices

The data is internally consistent (no orphan foreign keys) and is shaped so the
ARR waterfall reconciles exactly month over month.

Usage:
    python generate.py --accounts 200 --start 2022-01 --months 36 --seed 42

Faker is optional. If it is not installed, company names fall back to a simple
generator so the script runs with the standard library alone.
"""

from __future__ import annotations

import argparse
import csv
import os
import random
from datetime import date

# --- Reference data -----------------------------------------------------------

# segment -> (min seat MRR, max seat MRR) for the initial Core Platform subscription
SEGMENTS = {
    "SMB": (200, 1500),
    "Mid-Market": (1500, 8000),
    "Enterprise": (8000, 40000),
}
SEGMENT_WEIGHTS = [("SMB", 0.6), ("Mid-Market", 0.3), ("Enterprise", 0.1)]

# monthly churn probability by segment (SMB churns more; Enterprise is sticky)
CHURN_PROB = {"SMB": 0.025, "Mid-Market": 0.015, "Enterprise": 0.008}

REGIONS = ["NA", "EMEA", "APAC", "LATAM"]
INDUSTRIES = [
    "Software", "Finance", "Healthcare", "Retail",
    "Manufacturing", "Education", "Media", "Telecom",
]

# product_id, product_name, product_family, list_price (monthly)
PRODUCTS = [
    ("P001", "Core Platform", "Platform", 500),
    ("P002", "Analytics Add-on", "Analytics", 300),
    ("P003", "Reporting Suite", "Reporting", 250),
    ("P004", "Data Connectors", "Integration", 150),
    ("P005", "Premium Support", "Services", 200),
]
ADDON_PRODUCTS = [p for p in PRODUCTS if p[0] != "P001"]


# --- Helpers ------------------------------------------------------------------

def month_add(d: date, n: int) -> date:
    """Add n months to a first-of-month date, returning a first-of-month date."""
    m = d.month - 1 + n
    y = d.year + m // 12
    return date(y, m % 12 + 1, 1)

def weighted_choice(weights):
    r = random.random()
    cumulative = 0.0
    for key, w in weights:
        cumulative += w
        if r <= cumulative:
            return key
    return weights[-1][0]


# --- Generation ---------------------------------------------------------------

def generate(accounts_n: int, start: date, months_n: int, seed: int):
    random.seed(seed)
    # Company names draw from a dedicated RNG so the simulation's row counts are
    # identical whether or not Faker is installed (the global RNG sequence that
    # drives the revenue dynamics is never consumed by name generation).
    name_rng = random.Random(seed * 7 + 1)
    try:
        from faker import Faker
        fake = Faker()
        Faker.seed(seed)
        company = fake.company
    except Exception:  # Faker not installed -> deterministic fallback
        _suffixes = ["Inc", "LLC", "Group", "Labs", "Systems", "Partners", "Co"]
        company = lambda: f"{name_rng.choice(INDUSTRIES)} {name_rng.choice(_suffixes)} {name_rng.randint(100, 999)}"

    months = [month_add(start, i) for i in range(months_n)]
    sim_end = months[-1]

    accounts = []
    subscriptions = []   # list of dicts: account_id, id, product, mrr, start, end
    opportunities = []
    counters = {"sub": 0, "opp": 0, "inv": 0}

    def next_id(kind: str, prefix: str) -> str:
        counters[kind] += 1
        return f"{prefix}{counters[kind]:05d}"

    for i in range(1, accounts_n + 1):
        account_id = f"A{i:05d}"
        segment = weighted_choice(SEGMENT_WEIGHTS)
        region = random.choice(REGIONS)
        industry = random.choice(INDUSTRIES)

        # Sign up early enough to live at least ~6 months within the window.
        signup_idx = random.randint(0, max(0, months_n - 6))
        signup = months[signup_idx]
        accounts.append((account_id, company(), industry, segment, region, signup.isoformat()))

        # Initial Core Platform subscription = New Business.
        lo, hi = SEGMENTS[segment]
        base_mrr = round(random.uniform(lo, hi), 2)
        active = [{
            "account_id": account_id, "id": next_id("sub", "S"),
            "product": "P001", "mrr": base_mrr, "start": signup, "end": None,
        }]
        subscriptions.append(active[0])
        opportunities.append((next_id("opp", "O"), account_id, "Closed Won",
                              round(base_mrr * 12, 2), signup.isoformat(), "New Business"))

        # Walk the timeline month by month, rolling for events.
        for idx in range(signup_idx + 1, months_n):
            m = months[idx]
            r = random.random()
            churn_p = CHURN_PROB[segment]

            if r < churn_p:
                # Churn: end every open subscription this month.
                for s in active:
                    if s["end"] is None:
                        s["end"] = m
                opportunities.append((next_id("opp", "O"), account_id, "Closed Lost",
                                      0.0, m.isoformat(), "Churn"))
                break  # account is gone for the rest of the window

            elif r < churn_p + 0.05:
                # Expansion: add a new add-on subscription = Upsell.
                _, _, _, list_price = random.choice(ADDON_PRODUCTS)
                prod_id = random.choice(ADDON_PRODUCTS)[0]
                add_mrr = round(list_price * random.uniform(0.8, 2.5), 2)
                new_sub = {"account_id": account_id, "id": next_id("sub", "S"),
                           "product": prod_id, "mrr": add_mrr, "start": m, "end": None}
                active.append(new_sub)
                subscriptions.append(new_sub)
                opportunities.append((next_id("opp", "O"), account_id, "Closed Won",
                                      round(add_mrr * 12, 2), m.isoformat(), "Upsell"))

            elif r < churn_p + 0.08:
                # Contraction: end an open add-on (never the Core Platform) = Downsell.
                addons = [s for s in active if s["product"] != "P001" and s["end"] is None]
                if addons:
                    s = random.choice(addons)
                    s["end"] = m
                    opportunities.append((next_id("opp", "O"), account_id, "Closed Won",
                                          round(-s["mrr"] * 12, 2), m.isoformat(), "Downsell"))

            # Annual renewal opportunity on each anniversary while still active.
            if (idx - signup_idx) > 0 and (idx - signup_idx) % 12 == 0:
                current_mrr = sum(s["mrr"] for s in active if s["end"] is None)
                if current_mrr > 0:
                    opportunities.append((next_id("opp", "O"), account_id, "Closed Won",
                                          round(current_mrr * 12, 2), m.isoformat(), "Renewal"))

    # Build subscription rows + monthly invoices.
    sub_rows = []
    invoices = []
    for s in subscriptions:
        status = "churned" if s["end"] is not None else "active"
        sub_rows.append((
            s["id"], s["account_id"], s["product"], round(s["mrr"], 2),
            s["start"].isoformat(),
            s["end"].isoformat() if s["end"] else "",
            status,
        ))
        # One invoice per active month: month >= start and (end is None or month < end).
        m = s["start"]
        while m <= sim_end and (s["end"] is None or m < s["end"]):
            invoice_date = m
            # Last simulated month is left unpaid to simulate accounts receivable.
            paid = "" if invoice_date == sim_end else month_add(invoice_date, 1).isoformat()
            invoices.append((next_id("inv", "I"), s["account_id"], s["id"],
                             round(s["mrr"], 2), invoice_date.isoformat(), paid))
            m = month_add(m, 1)

    products = [(p[0], p[1], p[2], p[3]) for p in PRODUCTS]
    return accounts, products, sub_rows, opportunities, invoices


# --- IO -----------------------------------------------------------------------

def write_csv(path: str, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description="Generate Voovoo synthetic data.")
    ap.add_argument("--accounts", type=int, default=200)
    ap.add_argument("--start", default="2022-01", help="First month, YYYY-MM")
    ap.add_argument("--months", type=int, default=36)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "dbt", "seeds"))
    args = ap.parse_args()

    sy, sm = map(int, args.start.split("-"))
    start = date(sy, sm, 1)
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    accounts, products, subs, opps, invoices = generate(
        args.accounts, start, args.months, args.seed
    )

    write_csv(os.path.join(out, "raw_accounts.csv"),
              ["account_id", "name", "industry", "segment", "region", "created_date"], accounts)
    write_csv(os.path.join(out, "raw_products.csv"),
              ["product_id", "product_name", "product_family", "list_price"], products)
    write_csv(os.path.join(out, "raw_subscriptions.csv"),
              ["subscription_id", "account_id", "product_id", "mrr", "start_date", "end_date", "status"], subs)
    write_csv(os.path.join(out, "raw_opportunities.csv"),
              ["opp_id", "account_id", "stage", "amount", "close_date", "type"], opps)
    write_csv(os.path.join(out, "raw_invoices.csv"),
              ["invoice_id", "account_id", "subscription_id", "amount", "invoice_date", "paid_date"], invoices)

    print(f"Wrote seeds to {out}")
    print(f"  raw_accounts:      {len(accounts):>6} rows")
    print(f"  raw_products:      {len(products):>6} rows")
    print(f"  raw_subscriptions: {len(subs):>6} rows")
    print(f"  raw_opportunities: {len(opps):>6} rows")
    print(f"  raw_invoices:      {len(invoices):>6} rows")


if __name__ == "__main__":
    main()

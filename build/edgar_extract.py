"""Download annual financials from SEC EDGAR "company facts" (XBRL) and keep one
clean value per company and fiscal year.

Pure standard library + requests, so it runs the same on a laptop, in Colab or
on a bare server. The notebook embeds this code verbatim.
"""
import json
import time
from datetime import date

import requests

# SEC asks every client to identify itself and to stay under 10 requests/second.
USER_AGENT = "DevPulse research amine.benkhadda@aihube.com"

COMPANIES = {
    "Accenture": 1467373,
    "Cognizant": 1058290,
    "EPAM": 1352010,
    "Genpact": 1398659,
}

FIRST_YEAR, LAST_YEAR = 2019, 2025

# For each metric: the us-gaap tags to try, in order of preference.
FLOW_TAGS = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex_ppe": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "capex_software": ["PaymentsToDevelopSoftware", "PaymentsForSoftware"],
}
INSTANT_TAGS = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue"],
    "debt_noncurrent": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "debt_current": ["LongTermDebtCurrent", "DebtCurrent"],
}


def fetch_company_facts(cik, session=None):
    """Return the raw 'companyfacts' JSON for one CIK."""
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
    getter = session or requests
    resp = getter.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
    resp.raise_for_status()
    return resp.json()


def _d(s):
    return date.fromisoformat(s)


def annual_flow(facts, tags):
    """{period_end: value} for ~12-month duration facts reported in 10-K filings.

    When the same period is reported in several filings (each 10-K repeats the
    two previous years) the most recently filed value wins, so restatements are
    picked up."""
    out = {}
    for tag in tags:
        node = facts.get("us-gaap", {}).get(tag)
        if not node:
            continue
        best = {}
        for f in node["units"].get("USD", []):
            if not f.get("form", "").startswith("10-K") or "start" not in f:
                continue
            days = (_d(f["end"]) - _d(f["start"])).days
            if not 340 <= days <= 380:
                continue
            key = f["end"]
            if key not in best or f["filed"] > best[key]["filed"]:
                best[key] = f
        for end, f in best.items():
            out.setdefault(end, (f["val"], tag))
    return out


def annual_instant(facts, tags):
    """{period_end: value} for point-in-time facts (balance sheet) in 10-K filings."""
    out = {}
    for tag in tags:
        node = facts.get("us-gaap", {}).get(tag)
        if not node:
            continue
        best = {}
        for f in node["units"].get("USD", []):
            if not f.get("form", "").startswith("10-K") or "start" in f:
                continue
            key = f["end"]
            if key not in best or f["filed"] > best[key]["filed"]:
                best[key] = f
        for end, f in best.items():
            out.setdefault(end, (f["val"], tag))
    return out


def extract_company(name, facts):
    """One row per fiscal year, values in USD millions."""
    facts = facts["facts"]
    flows = {m: annual_flow(facts, t) for m, t in FLOW_TAGS.items()}
    insts = {m: annual_instant(facts, t) for m, t in INSTANT_TAGS.items()}
    rows = []
    for end in sorted(flows["revenue"]):
        year = _d(end).year
        if not FIRST_YEAR <= year <= LAST_YEAR:
            continue
        row = {"company": name, "fiscal_year": year, "period_end": end}
        tags = {}
        for m, series in {**flows, **insts}.items():
            if end in series:
                row[m], tags[m] = series[end][0] / 1e6, series[end][1]
            else:
                row[m], tags[m] = None, None
        row["debt_missing"] = row["debt_noncurrent"] is None and row["debt_current"] is None
        row["tags"] = json.dumps(tags, sort_keys=True)
        rows.append(row)
    return rows


def fetch_all(pause=0.2):
    rows = []
    with requests.Session() as s:
        for name, cik in COMPANIES.items():
            rows += extract_company(name, fetch_company_facts(cik, s))
            time.sleep(pause)
    return rows


def fetch_ecb_eurusd():
    """Annual average EUR/USD from the ECB data portal: {year: rate}."""
    url = ("https://data-api.ecb.europa.eu/service/data/EXR/A.USD.EUR.SP00.A"
           f"?format=csvdata&startPeriod={FIRST_YEAR}&endPeriod={LAST_YEAR}")
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    lines = resp.text.strip().splitlines()
    header = lines[0].split(",")
    iv, it = header.index("OBS_VALUE"), header.index("TIME_PERIOD")
    return {int(r.split(",")[it]): float(r.split(",")[iv]) for r in lines[1:]}

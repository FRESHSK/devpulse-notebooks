"""Generate notebooks/consulting_financials.ipynb from plain-text cells.

Run from the repository root:  python build/build_notebook.py
The extraction code is embedded verbatim from build/edgar_extract.py so the
notebook is self-contained (it must work when opened alone in Colab).
"""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
extract_src = (ROOT / "build" / "edgar_extract.py").read_text()
conclusions = (ROOT / "build" / "conclusions.md").read_text()

nb = nbf.v4.new_notebook()
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip("\n")))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip("\n")))

md("""
# How profitable are the big IT-consulting firms? Capgemini vs Accenture, Cognizant, EPAM and Genpact

**What this notebook does:** pulls the annual financial statements of five IT-services companies for 2019-2025, puts them on a comparable footing, and compares growth, profitability, cash generation and debt.

**Where the numbers come from**
- Accenture, Cognizant, EPAM, Genpact: SEC EDGAR "company facts" (XBRL data from their 10-K filings, US GAAP, USD).
- Capgemini: not an SEC registrant (listed in Paris, reports under IFRS in EUR). Ten figures per year were read by hand from its official full-year results press releases; every row of `data/capgemini_manual.csv` carries its source link.
- EUR/USD annual averages: European Central Bank.

**How to run:** Runtime > Run all. By default the notebook reads the saved data in `data/`, so it runs in seconds and always gives the same result. Set `REFRESH = True` in the first code cell to download everything again from the SEC and the ECB.

> **Not investment advice.** This is an educational analysis of public accounting data. It does not recommend buying or selling any security.
""")

code("""
import io
import json
import os
import urllib.request

import matplotlib.pyplot as plt
import pandas as pd

REFRESH = False   # True = download again from SEC EDGAR and the ECB (needs internet)
BASE_URL = "https://raw.githubusercontent.com/FRESHSK/devpulse-notebooks/main/data/"
os.makedirs("outputs", exist_ok=True)

pd.options.display.float_format = "{:,.1f}".format
""")

md("""
## 1. Getting the data

The next cell is the download code. It is only used when `REFRESH = True`.
Rules followed: the SEC asks every program to identify itself in the `User-Agent` header and to stay below 10 requests per second.
For each metric it keeps only full-year values from 10-K filings. Companies repeat the two previous years in each filing, so when a year appears several times the most recently filed value wins, which picks up restatements.
""")

code(extract_src)

code("""
def read_csv(name):
    \"\"\"Read a data file from ./data (cloned repo) or from GitHub (Colab).\"\"\"
    for folder in ("data", "../data"):
        local = os.path.join(folder, name)
        if os.path.exists(local):
            return pd.read_csv(local)
    with urllib.request.urlopen(BASE_URL + name) as resp:
        return pd.read_csv(io.BytesIO(resp.read()))


capgemini = read_csv("capgemini_manual.csv")   # EUR millions, hand-collected, with sources

if REFRESH:
    us = pd.DataFrame(fetch_all()).drop(columns=["tags"])
    fx = pd.Series(fetch_ecb_eurusd(), name="eur_usd_avg").rename_axis("year").reset_index()
    out_dir = "../data" if os.path.isdir("../data") else "data"
    os.makedirs(out_dir, exist_ok=True)
    us.to_csv(f"{out_dir}/edgar_annual.csv", index=False)
    fx.to_csv(f"{out_dir}/ecb_eurusd.csv", index=False)
else:
    us = read_csv("edgar_annual.csv")
    fx = read_csv("ecb_eurusd.csv")

print(f"{len(us)} company-years from EDGAR, {len(capgemini)} from Capgemini, FX {fx.year.min()}-{fx.year.max()}")
us.head(8)
""")

md("""
## 2. Making five companies comparable

| Metric | Definition used |
|---|---|
| Revenue | as reported |
| Operating margin | operating income / revenue (Capgemini: its IFRS *operating profit*, after other operating items, which is closest to US GAAP operating income; its own, higher "operating margin" is shown separately in the data file) |
| Net margin | net income (Capgemini: Group share) / revenue |
| Free cash flow (FCF) | US companies: operating cash flow minus capital expenditure on property, equipment and software (lease payments are already inside operating cash flow under US GAAP). Capgemini: its own *organic free cash flow*, which under IFRS also deducts lease repayments and adds back net interest, so that it is comparable |
| FCF conversion | FCF / net income |
| Net debt / revenue | (borrowings - cash) / revenue. For Capgemini, net debt as defined in its press release. A negative value means net cash. |

All ratios are computed in each company's own currency, so exchange rates do not distort them. Exchange rates are only used for the revenue-size table.

Three differences remain and are worth keeping in mind: Capgemini reports under IFRS and the others under US GAAP; fiscal years end in December except Accenture (31 August); and the capital expenditure and debt definitions are not word-for-word identical.
""")

code("""
us = us.copy()
us["capex"] = us["capex_ppe"].fillna(0) + us["capex_software"].fillna(0)
us["debt"] = us["debt_noncurrent"].fillna(0) + us["debt_current"].fillna(0)
us["net_debt"] = us["debt"] - us["cash"]

a = us[["company", "fiscal_year", "revenue", "operating_income", "net_income",
        "operating_cash_flow", "capex", "net_debt"]].copy()
a["currency"] = "USD"
a["fcf"] = a.operating_cash_flow - a.capex   # US GAAP: lease payments are already inside operating cash flow

c = pd.DataFrame({
    "company": "Capgemini",
    "fiscal_year": capgemini.fiscal_year,
    "revenue": capgemini.revenue_eur_m,
    "operating_income": capgemini.operating_profit_eur_m,
    "net_income": capgemini.net_profit_group_share_eur_m,
    "operating_cash_flow": capgemini.operating_cash_flow_eur_m,
    "capex": capgemini.capex_net_eur_m,
    "net_debt": capgemini.net_debt_eur_m,
    "currency": "EUR",
    "fcf": capgemini.organic_fcf_eur_m,   # IFRS: lease repayments are financing, so use Capgemini's organic FCF (after leases and net interest)
})

df = pd.concat([a, c], ignore_index=True).sort_values(["company", "fiscal_year"])

g = df.groupby("company")
m = pd.DataFrame({
    "company": df.company,
    "year": df.fiscal_year,
    "revenue_index": df.revenue / g.revenue.transform("first") * 100,
    "revenue_growth_pct": g.revenue.pct_change() * 100,
    "operating_margin_pct": df.operating_income / df.revenue * 100,
    "net_margin_pct": df.net_income / df.revenue * 100,
    "fcf_margin_pct": df.fcf / df.revenue * 100,
    "fcf_conversion_pct": df.fcf / df.net_income * 100,
    "net_debt_to_revenue_pct": df.net_debt / df.revenue * 100,
})

size = df.merge(fx, left_on="fiscal_year", right_on="year", how="left")
size["revenue_usd_bn"] = size.revenue.where(size.currency == "USD", size.revenue * size.eur_usd_avg) / 1000
print("Revenue in USD billions (Capgemini converted at the ECB annual average):")
size.pivot(index="fiscal_year", columns="company", values="revenue_usd_bn").round(1)
""")

md("""
## 3. Growth and profitability
""")

code("""
COLORS = {"Capgemini": "#0070AD", "Accenture": "#A100FF", "Cognizant": "#1B9E77",
          "EPAM": "#E6A100", "Genpact": "#D95F02"}
ORDER = ["Capgemini", "Accenture", "Cognizant", "EPAM", "Genpact"]


def line_chart(column, title, ylabel, fname, zero_line=False):
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=160)
    for name in ORDER:
        d = m[m.company == name].dropna(subset=[column])
        ax.plot(d.year, d[column], marker="o", linewidth=2.6 if name == "Capgemini" else 1.8,
                color=COLORS[name], label=name, zorder=3 if name == "Capgemini" else 2)
    if zero_line:
        ax.axhline(0, color="#555", linewidth=0.8)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.set_xticks(sorted(m.year.unique()))
    ax.grid(axis="y", alpha=0.25)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    fig.text(0.01, -0.02, "Sources: SEC EDGAR, Capgemini results releases. Accenture fiscal year ends 31 Aug.",
             fontsize=7, color="#666")
    fig.tight_layout()
    fig.savefig(f"outputs/{fname}", bbox_inches="tight")
    plt.show()


line_chart("revenue_index", "Revenue, indexed (2019 = 100)", "index", "revenue_index.png")
line_chart("operating_margin_pct", "Operating margin", "% of revenue", "operating_margin.png")
""")

code("""
line_chart("revenue_growth_pct", "Revenue growth, year on year (reported, includes acquisitions)",
           "% change", "revenue_growth.png", zero_line=True)
""")

md("""
## 4. Cash and debt
""")

code("""
line_chart("fcf_margin_pct", "Free cash flow margin", "% of revenue", "fcf_margin.png")
line_chart("net_debt_to_revenue_pct", "Net debt / revenue (negative = net cash)", "% of revenue",
           "net_debt_to_revenue.png", zero_line=True)
""")

code("""
latest = m[m.year == 2025].set_index("company").loc[ORDER]
five_year = (m[m.year.isin([2021, 2025])].pivot(index="company", columns="year", values="operating_margin_pct")
             .loc[ORDER])
summary = latest[["revenue_growth_pct", "operating_margin_pct", "net_margin_pct",
                  "fcf_margin_pct", "fcf_conversion_pct", "net_debt_to_revenue_pct"]]
summary.columns = ["Growth %", "Op. margin %", "Net margin %", "FCF margin %", "FCF / net income %", "Net debt / revenue %"]
summary.round(1)
""")

md(conclusions)

md("""
## 5. Limits of this analysis

- **Five companies, seven years.** Enough to see patterns, not enough to draw firm conclusions about the whole industry.
- **Accounting standards differ.** IFRS (Capgemini) and US GAAP (the others) treat some items differently, for example development costs and leases. Margins are close in concept but not identical.
- **Reported growth includes acquisitions.** Capgemini's jump in 2020-2022 includes the purchase of Altran; Genpact and EPAM also made acquisitions.
- **Net debt is not defined identically.** The US figures are borrowings minus cash read from the balance sheet; Capgemini's is the figure in its own press release. Where a US company has no tagged debt, it is counted as zero (Accenture has no long-term debt tag; EPAM has none for 2019).
- **Free cash flow is simplified** for the US companies as operating cash flow minus capital expenditure. For Capgemini the notebook uses its own "organic free cash flow", because under IFRS lease repayments sit in financing and must be deducted for a fair comparison; it also adjusts for net interest, which the US figures do not.
- **Different fiscal calendars.** Accenture's year ends in August, so its 2025 is not the same twelve months as the others' 2025.
- **Cross-check done.** The 2025 revenue and operating margin of the four US companies were compared with their own results releases and match; their free cash flow can differ slightly from the companies' own non-GAAP definitions.
- **Capgemini figures were typed in by hand** from the press releases; each row links to its source and the figures should be re-checked there before reuse.

*Educational analysis, not investment advice.*
""")

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
}
out = ROOT / "notebooks" / "consulting_financials.ipynb"
out.parent.mkdir(exist_ok=True)
nbf.write(nb, out)
print("wrote", out)

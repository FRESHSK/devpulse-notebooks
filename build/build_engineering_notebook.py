"""Generate notebooks/engineering_rd_financials.ipynb.  Run from the repo root:
python build/build_engineering_notebook.py"""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parent.parent
conclusions = (ROOT / "build" / "conclusions_engineering.md").read_text() if (ROOT / "build" / "conclusions_engineering.md").exists() else "## What the numbers say\n\n(to be written)"

nb = nbf.v4.new_notebook()
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip("\n")))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip("\n")))

md("""
# Engineering and R&D services: Capgemini vs Alten and Assystem

How profitable are the European engineering-services specialists compared with Capgemini, and how do they hold up when demand slows? This notebook compares **Capgemini, Alten and Assystem** over 2019-2025 and adds **Expleo** in an annex (limited data).

**Why these companies.** Alten is one of the largest European engineering and R&D services groups. Assystem is a smaller, nuclear- and infrastructure-focused engineering group. Capgemini is the bridge with the first notebook: its Engineering and R&D services business (the former Altran) is part of the group, but it does not report that business separately, so the group is shown.

**Data.** Every figure was read by hand from the companies' own full-year results press releases (Alten, Assystem, Capgemini). Each row of the data files carries the link to its source. All amounts are in EUR millions, so no currency conversion is needed.

**How to run:** Runtime > Run all. The notebook reads the saved files in `data/`, so it runs in seconds and always gives the same result.

> **Not investment advice.** This is an educational analysis of public accounting data. It does not recommend buying or selling any security.
""")

code("""
import io
import os
import urllib.request

import matplotlib.pyplot as plt
import pandas as pd

BASE_URL = "https://raw.githubusercontent.com/FRESHSK/devpulse-notebooks/main/data/"
os.makedirs("outputs", exist_ok=True)
pd.options.display.float_format = "{:,.1f}".format


def read_csv(name):
    \"\"\"Read a data file from ./data (cloned repo) or from GitHub (Colab).\"\"\"
    for folder in ("data", "../data"):
        local = os.path.join(folder, name)
        if os.path.exists(local):
            return pd.read_csv(local)
    with urllib.request.urlopen(BASE_URL + name) as resp:
        return pd.read_csv(io.BytesIO(resp.read()))


capgemini = read_csv("capgemini_manual.csv")      # from the first notebook
engineering = read_csv("engineering_manual.csv")   # Alten and Assystem
expleo = read_csv("expleo_via_assystem.csv")       # annex
print(len(capgemini), "Capgemini years,", len(engineering), "Alten/Assystem company-years,", len(expleo), "Expleo years")
""")

md("""
## 1. Making the companies comparable

Each company has its own headline profit measure. The notebook shows two, side by side.

| Metric | Capgemini | Alten | Assystem |
|---|---|---|---|
| **Adjusted margin** (company's own headline) | *Operating margin* | *Operating profit on activity* | *EBITA* (operating profit before non-recurring items) |
| **Operating profit** (after one-offs, goodwill impairment and share-based pay) | IFRS operating profit | Operating profit | Operating profit |
| **Free cash flow (FCF)** | *Organic FCF*: operating cash flow minus capex and lease repayments, adjusted for net interest | Net operating cash flow minus net operating investments and lease payments | Operating cash flow minus capex and lease repayments (excluding IFRS 16 basis) |
| **Net debt** | as reported (negative = net cash) | as reported (negative = net cash) | as reported, excluding IFRS 16 |

The adjusted margins are **not defined identically**: Alten's excludes share-based payments and goodwill impairment, Assystem's EBITA excludes non-recurring items, Capgemini's is its own adjusted measure. This is why the operating-profit margin is shown too: it includes the one-offs and is more comparable, but also noisier.
""")

md("""
## 2. Putting the data together
""")

code("""
cg = pd.DataFrame({
    "company": "Capgemini",
    "year": capgemini.fiscal_year,
    "revenue": capgemini.revenue_eur_m,
    "adj_profit": capgemini.operating_margin_eur_m,
    "op_profit": capgemini.operating_profit_eur_m,
    "fcf": capgemini.organic_fcf_eur_m,
    "net_debt": capgemini.net_debt_eur_m,
    "revenue_restated": pd.NA,
})
eng = engineering.rename(
    columns={"adj_operating_profit": "adj_profit", "operating_profit": "op_profit", "fcf_after_leases": "fcf"}
)[["company", "year", "revenue", "adj_profit", "op_profit", "fcf", "net_debt", "revenue_restated"]]

df = pd.concat([cg, eng], ignore_index=True).sort_values(["company", "year"]).reset_index(drop=True)

# Assystem sold activities to Expleo in 2021-2022 and restated its 2021 revenue (483.1 -> 445.4).
# To keep one continuous series, growth from 2022 on is computed on the restated base:
# revenue_chained = revenue x (first-reported 2021 / restated 2021) for years after 2021.
df["revenue_chained"] = df.revenue
for name, g in df.groupby("company"):
    restated = g.dropna(subset=["revenue_restated"])
    for _, r in restated.iterrows():
        factor = r.revenue / r.revenue_restated
        df.loc[(df.company == name) & (df.year > r.year), "revenue_chained"] = df.revenue * factor

g = df.groupby("company")
m = pd.DataFrame({
    "company": df.company,
    "year": df.year,
    "revenue_index": df.revenue_chained / g.revenue_chained.transform("first") * 100,
    "revenue_growth_pct": g.revenue_chained.pct_change() * 100,
    "adj_margin_pct": df.adj_profit / df.revenue * 100,
    "op_margin_pct": df.op_profit / df.revenue * 100,
    "fcf_margin_pct": df.fcf / df.revenue * 100,
    "net_debt_to_revenue_pct": df.net_debt / df.revenue * 100,
})
m["year"] = m.year.astype(int)
df.pivot(index="year", columns="company", values="revenue")
""")

md("""
## 3. Growth and profitability
""")

code("""
COLORS = {"Capgemini": "#0070AD", "Alten": "#C8102E", "Assystem": "#00A19A", "Expleo": "#6B7280"}
ORDER = ["Capgemini", "Alten", "Assystem"]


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
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    fig.text(0.01, -0.02, "Sources: company full-year results press releases (see data files).",
             fontsize=7, color="#666")
    fig.tight_layout()
    fig.savefig(f"outputs/{fname}", bbox_inches="tight")
    plt.show()


line_chart("revenue_index", "Revenue, indexed (2019 = 100; Assystem on a restated, chained basis)", "index", "eng_revenue_index.png")
line_chart("adj_margin_pct", "Adjusted margin (each company's own headline measure)", "% of revenue", "eng_adjusted_margin.png")
""")

code("""
line_chart("op_margin_pct", "Operating profit margin (after one-offs and impairments)", "% of revenue", "eng_operating_margin.png")
""")

md("""
## 4. Cash and debt
""")

code("""
line_chart("fcf_margin_pct", "Free cash flow margin (after lease payments)", "% of revenue", "eng_fcf_margin.png", zero_line=True)
line_chart("net_debt_to_revenue_pct", "Net debt / revenue (negative = net cash)", "% of revenue",
           "eng_net_debt_to_revenue.png", zero_line=True)
""")

md("""
## 5. Summary table
""")

code("""
def cagr(x):
    x = x.dropna()
    return ((x.iloc[-1] / x.iloc[0]) ** (1 / (len(x) - 1)) - 1) * 100


last = m[m.year == 2025].set_index("company")
summary = pd.DataFrame({
    "Revenue CAGR 2019-25 %": m.groupby("company").apply(lambda d: cagr(d.set_index("year").revenue_index), include_groups=False),
    "Adj. margin 2025 %": last.adj_margin_pct,
    "Adj. margin range %": m.groupby("company").adj_margin_pct.apply(lambda s: f"{s.min():.1f}-{s.max():.1f}"),
    "Op. margin 2025 %": last.op_margin_pct,
    "Avg FCF margin %": m.groupby("company").fcf_margin_pct.mean(),
    "Net debt / revenue 2025 %": last.net_debt_to_revenue_pct,
}).loc[ORDER]
summary.round(1)
""")

md("""
## 6. Annex: Expleo (limited data)

Expleo is Assystem's former sister company: Assystem holds 37.13% of it and publishes only its **revenue and EBITDA** (including IFRS 16), not its operating profit or cash flow. It is therefore shown here separately and **not** compared on the same footing as the three companies above. Data before 2020 is not included.
""")

code("""
expleo["ebitda_margin_pct"] = expleo.ebitda_ifrs16_eur_m / expleo.revenue_eur_m * 100
expleo["revenue_growth_pct"] = expleo.revenue_eur_m.pct_change() * 100

fig, ax = plt.subplots(figsize=(8, 4.5), dpi=160)
ax.bar(expleo.year, expleo.revenue_eur_m, color=COLORS["Expleo"], alpha=0.85, label="Revenue (EUR m)")
ax.set_ylabel("EUR million")
ax.set_xticks(expleo.year)
ax2 = ax.twinx()
ax2.plot(expleo.year, expleo.ebitda_margin_pct, marker="o", color=COLORS["Capgemini"], linewidth=2, label="EBITDA margin (right)")
ax2.set_ylabel("% of revenue")
ax2.set_ylim(0, 14)
ax.set_title("Expleo: revenue and EBITDA margin (IFRS 16), as reported by Assystem", loc="left", fontsize=11, fontweight="bold")
for side in ("top",):
    ax.spines[side].set_visible(False)
    ax2.spines[side].set_visible(False)
fig.legend(frameon=False, ncol=2, loc="lower center", bbox_to_anchor=(0.5, -0.04))
fig.tight_layout()
fig.savefig("outputs/eng_expleo.png", bbox_inches="tight")
plt.show()
expleo[["year", "revenue_eur_m", "revenue_growth_pct", "ebitda_ifrs16_eur_m", "ebitda_margin_pct"]].round(1)
""")

md(conclusions)

md("""
## 7. Limits of this analysis

- **Three companies, seven years** (plus one with partial data). Enough to see patterns, not enough to generalise about the whole sector.
- **Capgemini is a group**, not an engineering business. Its Engineering and R&D services activity is not reported separately, so its margin mixes consulting, technology and engineering work.
- **Adjusted margins are not defined identically** (see section 1). Compare trends within a company more than levels between companies.
- **One-off items distort single years.** Alten's 2022 operating profit includes a EUR 216.3m divestment gain; Alten's and Assystem's 2020 free cash flow was boosted by Covid-related working-capital release and tax deferrals; Alten's 2023 reported free cash flow (146.6) includes a EUR 37.1m exceptional tax, and its own adjusted figure is 183.7; Assystem's 2025 operating profit is after EUR 27.7m of share-based payments and EUR 11.9m of non-recurring costs.
- **Assystem restated its history.** It sold activities to Expleo in 2021-2022 and restated 2021 revenue from 483.1 to 445.4. Growth from 2022 on is computed on the restated base and chained to the earlier series. In 2023 it also sold its Pacific business (563.7 revenue excluding it, versus 577.5 reported); the reported figure is used.
- **Free cash flow is each company's own definition,** all after lease payments, but not word-for-word identical (see section 1).
- **Alten's 2025 figures** were published while the audit was still ongoing.
- **Expleo** is only partly covered (revenue and EBITDA reported by Assystem, which does not control it) and its 2020 and 2022 figures include business transferred from Assystem, so its growth is not organic.
- **Not included:** Segula (no reliable public figures), Indian engineering-services firms, and automotive suppliers, which are a different business.
- **Figures were typed in by hand** from the press releases; each row links to its source and the figures should be re-checked there before reuse.

*Educational analysis, not investment advice.*
""")

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
}
out = ROOT / "notebooks" / "engineering_rd_financials.ipynb"
out.parent.mkdir(exist_ok=True)
nbf.write(nb, out)
print("wrote", out)

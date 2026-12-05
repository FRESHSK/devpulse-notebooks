# devpulse-notebooks

Reproducible financial-analysis notebooks for the [DevPulse blog](https://blog.aihube.com).

## Notebooks

| Notebook | What it covers | Open |
|---|---|---|
| [`consulting_financials.ipynb`](notebooks/consulting_financials.ipynb) | Capgemini vs Accenture, Cognizant, EPAM and Genpact, 2019-2025: growth, margins, free cash flow, debt | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/FRESHSK/devpulse-notebooks/blob/main/notebooks/consulting_financials.ipynb) |
| [`engineering_rd_financials.ipynb`](notebooks/engineering_rd_financials.ipynb) | Capgemini vs Alten and Assystem (Expleo in an annex), 2019-2025: growth, adjusted and operating margins, free cash flow, debt | [![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/FRESHSK/devpulse-notebooks/blob/main/notebooks/engineering_rd_financials.ipynb) |

## Data

| File | Content | Source |
|---|---|---|
| `data/edgar_annual.csv` | Annual figures of the four US-listed companies, USD millions | SEC EDGAR company facts (10-K filings, US GAAP) |
| `data/capgemini_manual.csv` | Capgemini full-year figures, EUR millions, one source link per row | Capgemini full-year results press releases (IFRS), read by hand |
| `data/ecb_eurusd.csv` | EUR/USD annual averages | European Central Bank |

The notebook reads these files by default so a run is fast and always gives the same result.
Set `REFRESH = True` in its first code cell to download the SEC and ECB data again.

## Run locally

```bash
pip install -r requirements.txt jupyter
jupyter notebook notebooks/consulting_financials.ipynb
```

## Rebuild the notebook

The notebook is generated so its embedded download code stays identical to `build/edgar_extract.py`:

```bash
python build/build_notebook.py
```

## Notes

- The SEC asks API clients to identify themselves in the `User-Agent` header and to stay below 10 requests per second. Change the contact in `USER_AGENT` if you reuse the code.
- Educational analysis of public accounting data. **Not investment advice.**
- Code: MIT license. Source data belongs to the companies, the SEC and the ECB.

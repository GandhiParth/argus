# ARGUS — single-file dashboard generator

This project keeps the source maintainable (Jinja2 template, CSS and JavaScript are separate) but generates **one self-contained HTML file**. The output has no external CSS, JavaScript, font, image, or server dependency. Open the generated `.html` file directly in a browser.

## Files

```text
dashboard/
├── generate_dashboard.py
├── templates/
│   └── dashboard.html
└── static/
    ├── css/dashboard.css
    └── js/dashboard.js
```

## Install

```bash
uv add jinja2
```

## Generate from your Polars DataFrames

Assuming your frames are named `sector_rank_df`, `long_watchlist_df`, `short_watchlist_df`, and `ipo_df`:

```python
from dashboard.generate_dashboard import generate_dashboard

output_file = generate_dashboard(
    sector_rank_df=sector_rank_df,
    long_watchlist_df=long_watchlist_df,
    short_watchlist_df=short_watchlist_df,
    ipo_df=ipo_df,
    output_path="argus_dashboard.html",
)

print(f"Dashboard generated: {output_file}")
```

You can also pass `as_of_date="28 NOV 2026"` to override the displayed date.

## Expected DataFrame columns

- **Sectors:** `sector_rank`, `sector`, `stock_count`, `rs`, `rs_prev_week`, `rs_change`, `rs_pct_change`, `score`
- **Long:** `symbol`, `scan_type`, `rs`, `rs_prev_week`, `change_in_rank`, `fno_flag`, `close_sma_200_flag`, `52w_high_flag`, `sector`, `industry`, `sector_rank`
- **Short:** `symbol`, `scan_type`, `rs`, `rs_prev_week`, `change_in_rank`
- **IPO:** `symbol`

Extra columns are harmless; the page only displays the columns listed above. Nulls and non-finite floats are converted to JSON `null` before embedding.

## Behavior

- Dark charcoal theme with green/red indicators and horizontal navigation.
- Sector cards and sortable/searchable sector ranking table.
- Long filters: Top 3/5/10/all sector ranks, manual multi-sector selection, 200 SMA, 52-week high, F&O, and text search. Top-N and manual sector selections combine as an intersection.
- Short search and sorting; IPO search.
- Independent Long, Short and IPO selection clipboards, retained while navigating between pages in the same open browser tab.
- Copy selected symbols as comma-separated values or `NSE:`-prefixed values.

## Important

The output is a **snapshot** of the DataFrames at generation time. Run the Python function again after a new scan to refresh the dashboard. The generated HTML does not need Flask, FastAPI, a local web server, or internet access. Clipboard writing is subject to browser clipboard permissions; if unavailable, the page falls back to a copy prompt.

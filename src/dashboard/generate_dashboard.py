"""Generate a self-contained ARGUS dashboard HTML file from Polars DataFrames.

Usage from your project root:
    from dashboard.generate_dashboard import generate_dashboard
    generate_dashboard(sector_rank_df, long_watchlist_df,
                       short_watchlist_df, ipo_df,
                       output_path="argus_dashboard.html")
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

DASHBOARD_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = DASHBOARD_DIR / "templates"
STATIC_DIR = DASHBOARD_DIR / "static"


def _json_safe(value: Any) -> Any:
    """Convert common Polars/Python scalar values into strict JSON values."""
    if value is None:
        return None
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value) if value.is_finite() else None
    # Handle numpy scalar values without making numpy a hard dependency.
    if hasattr(value, "item") and callable(value.item):
        try:
            return _json_safe(value.item())
        except (ValueError, TypeError):
            pass
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    # Polars temporal / duration / enum values and other scalar objects.
    return str(value)


def _records(frame: Any, name: str) -> list[dict[str, Any]]:
    """Accept a Polars DataFrame (or an iterable of dictionaries)."""
    if frame is None:
        return []
    if hasattr(frame, "to_dicts"):
        rows = frame.to_dicts()
    else:
        rows = list(frame)
    if not all(isinstance(row, dict) for row in rows):
        raise TypeError(
            f"{name} must be a Polars DataFrame or iterable of dictionaries"
        )
    return [_json_safe(row) for row in rows]


def generate_dashboard(
    sector_rank_df: Any,
    long_watchlist_df: Any,
    short_watchlist_df: Any,
    ipo_df: Any,
    output_path: str | Path = "argus_dashboard.html",
    as_of_date: str | None = None,
) -> Path:
    """Render all dashboard assets and data into one portable HTML file."""
    sectors = _records(sector_rank_df, "sector_rank_df")
    long_rows = _records(long_watchlist_df, "long_watchlist_df")
    short_rows = _records(short_watchlist_df, "short_watchlist_df")
    ipo_rows = _records(ipo_df, "ipo_df")

    dashboard_data = {
        "sectors": sectors,
        "long": long_rows,
        "short": short_rows,
        "ipo": ipo_rows,
    }

    # Serialize strictly here so NaN/Infinity cannot produce invalid JavaScript.
    dashboard_json = json.dumps(
        dashboard_data,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    # Prevent embedded data from prematurely closing the JSON script element.
    dashboard_json = (
        dashboard_json.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )

    env = Environment(
        loader=FileSystemLoader(
            [str(TEMPLATE_DIR), str(STATIC_DIR / "css"), str(STATIC_DIR / "js")]
        ),
        autoescape=select_autoescape(["html", "xml", "j2"]),
    )
    template = env.get_template("dashboard.j2")
    html = template.render(
        dashboard_data_json=dashboard_json,
        sector_rank_data=sectors,
        long_watchlist_data=long_rows,
        short_watchlist_data=short_rows,
        ipo_data=ipo_rows,
        as_of_date=as_of_date or datetime.now().strftime("%d %b %Y").upper(),
    )

    destination = Path(output_path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")
    return destination


if __name__ == "__main__":
    raise SystemExit(
        "Import generate_dashboard() from your Argus pipeline and pass the four Polars DataFrames."
    )

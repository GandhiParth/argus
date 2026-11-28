import logging

import polars as pl

logger = logging.getLogger(__name__)


def long_sector_ranking(data: pl.DataFrame | pl.LazyFrame) -> pl.DataFrame:

    long_res = data.lazy()

    total_watchlist = (
        long_res.filter(pl.col("rs_flag") & pl.col("scan_flag"))
        .select(pl.col("symbol").n_unique())
        .collect()
        .item()
    )

    sector_rank_df = (
        long_res.filter(pl.col("rs_flag") & pl.col("scan_flag"))
        .group_by("sector")
        .agg(
            pl.col("symbol").len().alias("stock_count"),
            pl.col("rs").mean().round().alias("rs"),
            pl.col("rs_prev_week").mean().round().alias("rs_prev_week"),
        )
        .with_columns(
            (pl.col("rs") - pl.col("rs_prev_week")).round().alias("rs_change"),
            ((pl.col("rs") - pl.col("rs_prev_week")) * 100 / pl.col("rs_prev_week"))
            .clip(upper_bound=100)
            .round()
            .alias("rs_pct_change"),
            (pl.col("stock_count") * 100 / total_watchlist)
            .round(2)
            .alias("watchlist_contribution_pct"),
        )
        .with_columns(
            (0.50 * pl.col("rs") + 0.50 * pl.col("watchlist_contribution_pct"))
            .round(2)
            .alias("score")
        )
        .sort("score", descending=True)
        .with_row_index("sector_rank", offset=1)
        .collect()
    )

    return sector_rank_df


def long_watchlist(
    long_data: pl.DataFrame | pl.LazyFrame,
    sector_rank_data: pl.DataFrame | pl.LazyFrame,
) -> pl.LazyFrame:

    long_res = long_data.lazy()
    sector_res = sector_rank_data.lazy()

    res = (
        long_res.filter(pl.col("rs_flag") & pl.col("scan_flag"))
        .join(
            sector_res.select("sector_rank", "sector"),
            on="sector",
            how="left",
        )
        .drop("scan_flag", "rs_flag", "macro_economic_sector", "basic_industry")
        .sort(
            ["sector_rank", "rs"],
            descending=[False, True],
            nulls_last=True,
        )
        .collect()
    )

    return res


def short_watchlist(data: pl.DataFrame | pl.LazyFrame) -> pl.DataFrame:

    res = (
        data.lazy()
        .filter(pl.col("rs_flag") & pl.col("fno_flag"))
        .select(
            [
                "symbol",
                "scan_type",
                "rs",
                "rs_prev_week",
                "change_in_rank",
            ]
        )
        .collect()
    )

    return res

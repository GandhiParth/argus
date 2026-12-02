import logging
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import polars as pl
from dateutil.relativedelta import relativedelta
from nse import NSE

from brokers.kite import KiteLogin
from compute import (
    agg_scan_results,
    cal_stocks_rs,
    fetch_nse_industry_classification,
    gen_nse_base_population,
    long_sector_ranking,
    long_watchlist,
    run_scanner,
    short_watchlist,
)
from config.brokers import KiteConfig
from config.compute import ScannerConfig
from config.file_paths import FilePathConfig
from dashboard.generate_dashboard import generate_dashboard
from ingest import fetch_nse_fno_stocks, fetch_nse_hist_data, fetch_nse_indices_data

logger = logging.getLogger()


def kite_process(credentials_path: Path, end_date: datetime, lookback_months: int):
    kite_conn = KiteLogin(credentials_path).auto_login()

    start_date = end_date - relativedelta(months=lookback_months)
    end_date_str = end_date.strftime("%Y-%m-%d")

    fetch_nse_hist_data(
        kite_conn=kite_conn,
        start_date=start_date.strftime("%Y-%m-%d %H:%M:%S"),
        end_date=end_date.strftime("%Y-%m-%d %H:%M:%S"),
        frequency="day",
        save_path=end_date_str,
    )

    fetch_nse_indices_data(
        kite_conn=kite_conn,
        start_date=start_date.strftime("%Y-%m-%d %H:%M:%S"),
        end_date=end_date.strftime("%Y-%m-%d %H:%M:%S"),
        frequency="day",
    )

    fetch_nse_fno_stocks(kite_conn=kite_conn, save_path=end_date_str)


def data_processing(
    frequency: str,
    end_date: datetime,
    file_paths: FilePathConfig,
    nse_api: NSE,
    scan_conf: ScannerConfig,
):
    _tbl_name = KiteConfig.get_db_tbl(
        data_type=KiteConfig.TYP_STOCKS, frequency=frequency, failed_tbl=False
    )

    stock_ohlcv_data = pl.read_database_uri(
        query=f"SELECT * from {_tbl_name}", uri=KiteConfig.DB_CONN, engine="connectorx"
    )

    ## Generate Base Population ##
    base_population_data = gen_nse_base_population(data=stock_ohlcv_data)
    base_population_data.write_csv(file_paths.base_population)

    fetch_nse_industry_classification(
        nse_api=nse_api,
        symbol_list=base_population_data.get_column("symbol").to_list(),
        file_paths=file_paths,
    )

    ## Run Scanner ##
    nse_fno_stock_data = pl.read_csv(file_paths.nse_fno_list)
    run_scanner(
        base_pop_data=base_population_data,
        stock_ohlcv_data=stock_ohlcv_data,
        fno_stocks=nse_fno_stock_data,
        end_date=end_date,
        scan_conf=scan_conf,
        file_paths=file_paths,
    )

    ## Calculate RS ##

    base_population_stocks_list = base_population_data.get_column("symbol").to_list()

    _ind_tbl_name = KiteConfig.get_db_tbl(
        data_type=KiteConfig.TYP_INDICES, frequency=frequency, failed_tbl=False
    )
    _stock_tbl_name = KiteConfig.get_db_tbl(
        data_type=KiteConfig.TYP_STOCKS, frequency=frequency, failed_tbl=False
    )

    stock_ohlcv_data = pl.read_database_uri(
        query=f"SELECT * from {_stock_tbl_name}",
        uri=KiteConfig.DB_CONN,
        engine="connectorx",
    ).filter(pl.col("symbol").is_in(base_population_stocks_list))

    indices_ohlcv_data = pl.read_database_uri(
        query=f"SELECT * from {_ind_tbl_name}",
        uri=KiteConfig.DB_CONN,
        engine="connectorx",
    ).filter(pl.col("symbol") == "NIFTY MIDSML 400")

    rs_df = cal_stocks_rs(
        indices_df=indices_ohlcv_data,
        stocks_df=stock_ohlcv_data,
        end_date=end_date,
        scan_conf=scan_conf,
    )
    rs_df.write_csv(file_paths.relative_strength)

    ## Aggregate Scan Results ##
    long_res, short_res = agg_scan_results(scan_conf=scan_conf, file_paths=file_paths)

    sector_rank_data = long_sector_ranking(data=long_res)
    long_watchlist_data = long_watchlist(
        long_data=long_res, sector_rank_data=sector_rank_data
    )
    short_watchlist_data = short_watchlist(data=short_res)
    ipo_watchlist_data = (
        pl.scan_csv(file_paths.base_population)
        .filter(pl.col("ipo_pop_flag"))
        .select("symbol")
        .sort("symbol")
        .collect()
    )

    output_file = generate_dashboard(
        sector_rank_df=sector_rank_data,
        long_watchlist_df=long_watchlist_data,
        short_watchlist_df=short_watchlist_data,
        ipo_df=ipo_watchlist_data,
        output_path=file_paths.dashboard,
        as_of_date=end_date.strftime("%d %b %Y").upper(),
    )

    destination = file_paths.deploy_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(output_file, destination)

    logger.info(f"Dashboard generated: {output_file}")


def git_commit_push(date: str) -> None:
    repo_dir = Path.home() / "argus_store"

    def run_git(*args):
        subprocess.run(
            ["git", "-C", str(repo_dir), *args],
            check=True,
        )

    run_git("add", ".")

    # Commit only if there are staged changes
    result = subprocess.run(["git", "-C", str(repo_dir), "diff", "--cached", "--quiet"])

    if result.returncode == 0:
        print("No changes to commit.")
        return

    if result.returncode != 1:
        raise RuntimeError("Unable to check Git changes.")

    run_git("commit", "-m", f"Adding data for date {date}")
    run_git("push", "origin", "main")

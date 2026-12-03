import argparse
import logging
import shutil
from datetime import datetime
from zoneinfo import ZoneInfo

from nse import NSE

from brokers.nse import NSEClient
from conf import KITE_CREDENTIALS_PATH
from config.base import StorageConfig
from config.compute import ScannerConfig
from config.file_paths import FilePathConfig
from process_helper import data_processing, git_commit_push, kite_process
from utils import setup_logger

logger = logging.getLogger(__name__)
setup_logger()


def _parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(description="Argus Market Scanner")

    parser.add_argument(
        "--date",
        type=lambda x: datetime.strptime(x, "%Y-%m-%d"),
        default=None,
        help="Date to run the scanner (YYYY-MM-DD). Defaults to system date.",
    )

    return parser.parse_args()


def run_pipeline(
    end_date: datetime,
    hist_data_lookback: int,
    file_paths: FilePathConfig,
    nse_api: NSE,
    scan_conf: ScannerConfig,
    _frequency="day",
    _kite_cred_path=KITE_CREDENTIALS_PATH,
):
    kite_process(
        credentials_path=_kite_cred_path,
        end_date=end_date,
        lookback_months=hist_data_lookback,
    )
    data_processing(
        frequency=_frequency,
        end_date=end_date,
        file_paths=file_paths,
        nse_api=nse_api,
        scan_conf=scan_conf,
    )


def process():
    args = _parse_args()

    end_date = args.date or datetime.now(ZoneInfo("Asia/Kolkata")).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    end_date_str = end_date.strftime("%Y-%m-%d")
    file_paths = FilePathConfig(end_date_str)
    # nse_api = NSE(
    #     ".",
    #     use_http2=False,
    #     timeout=30,
    # )

    nse_api = NSEClient(requests_per_second=2)

    logger.info(f"Running for date: {end_date_str}")

    run_pipeline(
        end_date=end_date,
        hist_data_lookback=15,
        file_paths=file_paths,
        nse_api=nse_api,
        scan_conf=ScannerConfig,
    )
    git_commit_push(date=end_date_str)

    del_folder = StorageConfig().tmp_root()
    if del_folder.exists():
        shutil.rmtree(del_folder)


if __name__ == "__main__":
    process()

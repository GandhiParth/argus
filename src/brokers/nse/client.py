import logging
import time
from threading import Lock
from typing import Any

from curl_cffi import requests

logger = logging.getLogger(__name__)


class NSEClient:
    BASE_URL = "https://www.nseindia.in"

    OPTION_CHAIN_URL = f"{BASE_URL}/option-chain"

    QUOTE_URL = f"{BASE_URL}/api/NextApi/apiClient/GetQuoteApi"

    def __init__(
        self,
        requests_per_second: float = 2.0,
    ):
        if requests_per_second <= 0:
            raise ValueError("Rate must be greater than zero")

        self.min_interval = 1.0 / requests_per_second
        self._last_request = 0.0
        self._rate_limit_lock = Lock()

        self.session = requests.Session(impersonate="chrome")

        self.session.headers.update(
            {
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": f"{self.BASE_URL}/",
            }
        )

        self._initialize_session()

    def _initialize_session(self):
        response = self.session.get(
            self.OPTION_CHAIN_URL,
            timeout=30,
        )
        response.raise_for_status()

        logger.info("NSE session initialized")

    def _wait_for_rate_limit(self):
        with self._rate_limit_lock:
            elapsed = time.monotonic() - self._last_request
            wait_time = self.min_interval - elapsed

            if wait_time > 0:
                time.sleep(wait_time)

            self._last_request = time.monotonic()

    def get_detailed_scrip_data(
        self,
        symbol: str,
        series: str = "eq",
        market_type: str = "n",
    ) -> dict[str, Any]:

        params = {
            "functionName": "getSymbolData",
            "marketType": market_type.upper(),
            "series": series.upper(),
            "symbol": symbol.upper(),
        }

        self._wait_for_rate_limit()

        response = self.session.get(
            self.QUOTE_URL,
            params=params,
            timeout=30,
        )

        response.raise_for_status()

        return response.json()

    def close(self):
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

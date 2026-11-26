import requests
import logging

logger = logging.getLogger(__name__)

from datetime import date, timedelta

URL = "https://api.frankfurter.dev/v2/rates"
yesterday = date.today() - timedelta(days=1)

PARAMS = {
    "base": "IDR",
    "date": yesterday
}

def fetch_exchange_rate():
    logger.info("Fetching exchange_rate")
    response = requests.get(
        URL,
        params=PARAMS,
        timeout=30
    )
    logger.info("Fetched exchange_rate")

    response.raise_for_status()

    data = response.json()

    return [x for x in data]
import logging
import os
from dotenv import load_dotenv

load_dotenv()

IS_PRODUCTION = os.getenv("ENV") == "production"

def setup_logging() -> None:

    log_format = '%(asctime)s - %(levelname)s - [%(filename)s] - %(message)s' if IS_PRODUCTION else '%(asctime)s - %(levelname)s - [%(pathname)s] - %(message)s'

    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        datefmt='%Y-%m-%d %H:%M:%S'
    )
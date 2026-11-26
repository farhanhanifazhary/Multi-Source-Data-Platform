import logging
from src.utils.logger import setup_logging
from runner.runner import run_purchase_orders_ingestion, run_exchange_rates_transformation

logger = logging.getLogger(__name__)

def main():
    setup_logging()

    logger.info("Aplication started")
    run_purchase_orders_ingestion()
    run_exchange_rates_transformation()
    
if __name__ == "__main__":
    main()

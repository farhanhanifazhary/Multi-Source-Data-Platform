import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import logging

logger = logging.getLogger(__name__)

import pandas as pd
from pydantic import BaseModel, Field, ValidationError
from datetime import date

class ExchangeRate(BaseModel):
    date: date
    base: str = Field(min_length=3, max_length=4, pattern=r"^[A-Z]{3}$")
    quote: str = Field(min_length=3, max_length=4, pattern=r"^[A-Z]{3,4}$")
    rate: float = Field(gt=0, allow_inf_nan=False)

def filter_valid_data(exchange_rates: list):
    expected_fields = {"date", "base", "quote", "rate"}
    unexpected_fields_detected = False
    valid_data = []

    for data in exchange_rates:
        if not expected_fields.issubset(data.keys()):
            unexpected_fields_detected = True
            logger.warning(f"Unexpected fields. Please check them: {data.keys()}")
        try:
            validated = ExchangeRate.model_validate(data)

            if validated.quote != "IDR":
                validated.quote = "IDR"

            valid_data.append(validated.model_dump(mode="json"))

        except ValidationError as e:
            logger.warning(f"Validation error: {e}")
            continue
    if unexpected_fields_detected:
        # Send alert to Data Engineer
        raise Exception("Data isn't valid")
    
    return valid_data

def data_frame(data: list[dict] = None, columns=None):
    return pd.DataFrame(data, columns=columns)

def clean_data(data: list[dict]):
    df = data_frame(data)
    
    df.drop_duplicates(inplace=True)
    df.dropna(inplace=True)

    return df

def transform_data(data: list[dict]):
    cleaned_df = clean_data(data)
    cols = ["date", "currency_code", "rate_to_idr"]
    transform_df = data_frame(columns=cols)

    transform_df['date'] = cleaned_df['date']
    transform_df['currency_code'] = cleaned_df['base']
    transform_df['rate_to_idr'] = 1 / cleaned_df['rate']

    return transform_df
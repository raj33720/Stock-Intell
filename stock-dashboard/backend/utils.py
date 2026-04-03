import datetime as dt
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
import pandas as pd
import yfinance as yf
from sqlalchemy import delete, func, select

from backend.database import SessionLocal
from backend.models import Stock


DATA_FILE = Path(__file__).resolve().parent / "data" / "stocks.csv"
DEFAULT_START_DATE = "2024-01-01"
DEFAULT_END_DATE = "2025-01-01"
DEFAULT_INDIAN_SYMBOLS = [
    "INFY.NS",
    "TCS.NS",
    "RELIANCE.NS",
    "HDFCBANK.NS",
    "ICICIBANK.NS",
]
REQUIRED_COLUMNS = ["date", "symbol", "open", "close", "high", "low", "volume"]
YFINANCE_RENAME_MAP = {
    "Date": "date",
    "Open": "open",
    "Close": "close",
    "High": "high",
    "Low": "low",
    "Volume": "volume",
    "Symbol": "symbol",
}


def normalize_symbol(symbol: str) -> str:
    return symbol.replace(".NS", "").upper().strip()


def load_stock_data(csv_path: Path | None = None) -> pd.DataFrame:
    dataset_path = csv_path or DATA_FILE
    if not dataset_path.exists():
        refresh_csv_from_yfinance(dataset_path)

    dataframe = pd.read_csv(dataset_path)
    dataframe = dataframe.rename(columns=YFINANCE_RENAME_MAP)
    missing_columns = set(REQUIRED_COLUMNS) - set(dataframe.columns)
    if missing_columns:
        raise ValueError(f"Missing required columns: {sorted(missing_columns)}")
    return dataframe


def process_stock_data(dataframe: pd.DataFrame) -> pd.DataFrame:
    df = dataframe.copy().rename(columns=YFINANCE_RENAME_MAP)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["symbol"] = df["symbol"].astype(str).map(normalize_symbol)

    numeric_columns = ["open", "close", "high", "low", "volume"]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=["date", "symbol"])
    df = df.sort_values(["symbol", "date"]).drop_duplicates(subset=["symbol", "date"], keep="last")

    transformed_groups: list[pd.DataFrame] = []
    for _, group in df.groupby("symbol"):
        symbol_frame = group.copy().sort_values("date")
        symbol_frame[["open", "close", "high", "low", "volume"]] = symbol_frame[
            ["open", "close", "high", "low", "volume"]
        ].ffill()
        symbol_frame = symbol_frame.dropna(subset=["open", "close", "high", "low", "volume"])

        safe_open = symbol_frame["open"].replace(0, np.nan)
        symbol_frame["daily_return"] = ((symbol_frame["close"] - symbol_frame["open"]) / safe_open).fillna(0.0)
        symbol_frame["moving_avg_7"] = symbol_frame["close"].rolling(window=7, min_periods=1).mean()
        symbol_frame["52_week_high"] = symbol_frame["close"].rolling(window=252, min_periods=1).max()
        symbol_frame["52_week_low"] = symbol_frame["close"].rolling(window=252, min_periods=1).min()
        symbol_frame["volatility"] = (
            symbol_frame["daily_return"].rolling(window=7, min_periods=2).std().fillna(0.0)
        )

        transformed_groups.append(symbol_frame)

    if not transformed_groups:
        raise ValueError("No valid stock rows were available after processing.")

    processed = pd.concat(transformed_groups, ignore_index=True)
    processed["volume"] = processed["volume"].round().astype(int)
    processed["date"] = pd.to_datetime(processed["date"]).dt.date
    return processed[
        [
            "date",
            "symbol",
            "open",
            "close",
            "high",
            "low",
            "volume",
            "daily_return",
            "moving_avg_7",
            "52_week_high",
            "52_week_low",
            "volatility",
        ]
    ]


def load_and_process_stock_data(csv_path: Path | None = None) -> pd.DataFrame:
    return process_stock_data(load_stock_data(csv_path))


def fetch_yfinance_data(
    symbols: Sequence[str] | None = None,
    start: str = DEFAULT_START_DATE,
    end: str = DEFAULT_END_DATE,
) -> pd.DataFrame:
    selected_symbols = list(symbols or DEFAULT_INDIAN_SYMBOLS)
    all_data: list[pd.DataFrame] = []

    for stock in selected_symbols:
        dataframe = yf.download(stock, start=start, end=end, auto_adjust=False, progress=False)
        if dataframe.empty:
            continue

        if isinstance(dataframe.columns, pd.MultiIndex):
            dataframe.columns = [column[0] for column in dataframe.columns]

        dataframe = dataframe.reset_index()
        dataframe["symbol"] = normalize_symbol(stock)
        dataframe = dataframe.rename(columns=YFINANCE_RENAME_MAP)
        all_data.append(dataframe[["date", "symbol", "open", "close", "high", "low", "volume"]])

    if not all_data:
        raise ValueError("No data was returned from yfinance for the selected Indian stocks.")
    return pd.concat(all_data, ignore_index=True)


def refresh_csv_from_yfinance(
    csv_path: Path | None = None,
    symbols: Sequence[str] | None = None,
    start: str = DEFAULT_START_DATE,
    end: str = DEFAULT_END_DATE,
) -> pd.DataFrame:
    destination = csv_path or DATA_FILE
    destination.parent.mkdir(parents=True, exist_ok=True)
    raw_data = fetch_yfinance_data(symbols=symbols, start=start, end=end)
    processed = process_stock_data(raw_data)
    processed.to_csv(destination, index=False)
    return processed


def seed_database_from_csv(force_refresh: bool = False) -> None:
    dataframe = load_and_process_stock_data()
    incoming_symbols = set(dataframe["symbol"].unique())

    with SessionLocal() as db:
        existing_symbols = {
            row[0] for row in db.execute(select(Stock.symbol).distinct()).all() if row[0] is not None
        }
        existing_count = db.execute(select(func.count()).select_from(Stock)).scalar_one()
        should_reload = force_refresh or existing_count == 0 or existing_symbols != incoming_symbols or existing_count != len(dataframe)

        if not should_reload:
            return

        db.execute(delete(Stock))
        db.commit()

        records = [
            Stock(
                symbol=row.symbol,
                date=row.date,
                open=float(row.open),
                close=float(row.close),
                high=float(row.high),
                low=float(row.low),
                volume=int(row.volume),
                daily_return=float(row.daily_return),
                moving_avg_7=float(row.moving_avg_7),
            )
            for row in dataframe.itertuples(index=False)
        ]
        db.bulk_save_objects(records)
        db.commit()


def dataframe_from_orm(records: list[Stock]) -> pd.DataFrame:
    rows = [
        {
            "date": item.date,
            "symbol": item.symbol,
            "open": item.open,
            "close": item.close,
            "high": item.high,
            "low": item.low,
            "volume": item.volume,
            "daily_return": item.daily_return,
            "moving_avg_7": item.moving_avg_7,
        }
        for item in records
    ]
    dataframe = pd.DataFrame(rows)
    if dataframe.empty:
        return dataframe

    dataframe["date"] = pd.to_datetime(dataframe["date"])
    dataframe = dataframe.sort_values(["symbol", "date"]).reset_index(drop=True)
    dataframe["volatility"] = (
        dataframe.groupby("symbol")["daily_return"].transform(lambda values: values.rolling(window=7, min_periods=2).std())
        .fillna(0.0)
    )
    dataframe["52_week_high"] = (
        dataframe.groupby("symbol")["close"].transform(lambda values: values.rolling(window=252, min_periods=1).max())
    )
    dataframe["52_week_low"] = (
        dataframe.groupby("symbol")["close"].transform(lambda values: values.rolling(window=252, min_periods=1).min())
    )
    return dataframe


def build_prediction(dataframe: pd.DataFrame, days: int = 5) -> list[dict[str, dt.date | float]]:
    if dataframe.empty:
        return []

    window = dataframe.tail(min(30, len(dataframe))).copy().reset_index(drop=True)
    x_axis = np.arange(len(window), dtype=float)
    y_axis = window["close"].astype(float).to_numpy()

    if len(window) == 1:
        slope = 0.0
        intercept = float(y_axis[-1])
    else:
        slope, intercept = np.polyfit(x_axis, y_axis, 1)

    last_date = pd.to_datetime(window["date"].iloc[-1])
    future_dates = pd.bdate_range(last_date + pd.offsets.BDay(1), periods=days)

    predictions: list[dict[str, dt.date | float]] = []
    start_index = len(window)
    for offset, future_date in enumerate(future_dates):
        predicted_close = float(slope * (start_index + offset) + intercept)
        predictions.append(
            {
                "date": future_date.date(),
                "predicted_close": round(max(predicted_close, 0.0), 2),
            }
        )
    return predictions

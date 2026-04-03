import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import models, schemas, utils


def _get_symbol_records(db: Session, symbol: str) -> list[models.Stock]:
    normalized_symbol = utils.normalize_symbol(symbol)
    statement = (
        select(models.Stock)
        .where(models.Stock.symbol == normalized_symbol)
        .order_by(models.Stock.date.asc())
    )
    records = db.execute(statement).scalars().all()
    if not records:
        raise ValueError(f"Symbol '{normalized_symbol}' was not found.")
    return records


def get_companies(db: Session) -> schemas.CompanyListResponse:
    statement = select(models.Stock.symbol).distinct().order_by(models.Stock.symbol.asc())
    companies = [row[0] for row in db.execute(statement).all()]
    return schemas.CompanyListResponse(companies=companies)


def get_stock_history(db: Session, symbol: str, days: int = 30) -> schemas.StockHistoryResponse:
    records = _get_symbol_records(db, symbol)
    dataframe = utils.dataframe_from_orm(records).tail(days)

    points = [
        schemas.StockDataPoint(
            date=row.date.date(),
            symbol=row.symbol,
            open=round(float(row.open), 2),
            close=round(float(row.close), 2),
            high=round(float(row.high), 2),
            low=round(float(row.low), 2),
            volume=int(row.volume),
            daily_return=round(float(row.daily_return), 6),
            moving_avg_7=round(float(row.moving_avg_7), 2),
            volatility=round(float(row.volatility), 6),
        )
        for row in dataframe.itertuples(index=False)
    ]
    return schemas.StockHistoryResponse(symbol=utils.normalize_symbol(symbol), range_days=days, data=points)


def get_stock_summary(db: Session, symbol: str) -> schemas.SummaryResponse:
    records = _get_symbol_records(db, symbol)
    dataframe = utils.dataframe_from_orm(records)
    last_date = dataframe["date"].max()
    trailing_year = dataframe[dataframe["date"] >= (last_date - pd.Timedelta(days=365))]

    return schemas.SummaryResponse(
        symbol=utils.normalize_symbol(symbol),
        week_52_high=round(float(trailing_year["close"].max()), 2),
        week_52_low=round(float(trailing_year["close"].min()), 2),
        average_close=round(float(dataframe["close"].mean()), 2),
        latest_close=round(float(dataframe["close"].iloc[-1]), 2),
        latest_return=round(float(dataframe["daily_return"].iloc[-1]), 6),
    )


def _build_compare_metrics(symbol: str, dataframe: pd.DataFrame) -> schemas.CompareStockMetrics:
    latest_volatility = float(dataframe["volatility"].iloc[-1]) if "volatility" in dataframe else 0.0
    return schemas.CompareStockMetrics(
        symbol=utils.normalize_symbol(symbol),
        average_return=round(float(dataframe["daily_return"].mean()), 6),
        volatility=round(latest_volatility, 6),
        latest_close=round(float(dataframe["close"].iloc[-1]), 2),
    )


def compare_stocks(db: Session, symbol1: str, symbol2: str) -> schemas.CompareResponse:
    first = utils.dataframe_from_orm(_get_symbol_records(db, symbol1))
    second = utils.dataframe_from_orm(_get_symbol_records(db, symbol2))
    return schemas.CompareResponse(
        primary=_build_compare_metrics(symbol1, first),
        secondary=_build_compare_metrics(symbol2, second),
    )


def get_top_movers(db: Session, limit: int = 5) -> schemas.TopMoversResponse:
    statement = select(models.Stock).order_by(models.Stock.symbol.asc(), models.Stock.date.asc())
    records = db.execute(statement).scalars().all()
    if not records:
        return schemas.TopMoversResponse(gainers=[], losers=[])

    rows = [
        {
            "date": item.date,
            "symbol": item.symbol,
            "close": item.close,
            "daily_return": item.daily_return,
        }
        for item in records
    ]
    dataframe = pd.DataFrame(rows)
    dataframe["date"] = pd.to_datetime(dataframe["date"])
    latest_rows = (
        dataframe.sort_values(["symbol", "date"])
        .groupby("symbol", as_index=False)
        .tail(1)
        .sort_values("daily_return", ascending=False)
    )

    gainers = [
        schemas.TopMoverItem(
            symbol=row.symbol,
            latest_return=round(float(row.daily_return), 6),
            latest_close=round(float(row.close), 2),
        )
        for row in latest_rows.head(limit).itertuples(index=False)
    ]
    losers = [
        schemas.TopMoverItem(
            symbol=row.symbol,
            latest_return=round(float(row.daily_return), 6),
            latest_close=round(float(row.close), 2),
        )
        for row in latest_rows.sort_values("daily_return", ascending=True).head(limit).itertuples(index=False)
    ]
    return schemas.TopMoversResponse(gainers=gainers, losers=losers)


def predict_stock(db: Session, symbol: str, days: int = 5) -> schemas.PredictionResponse:
    dataframe = utils.dataframe_from_orm(_get_symbol_records(db, symbol))
    predictions = [schemas.PredictionPoint(**entry) for entry in utils.build_prediction(dataframe, days)]
    return schemas.PredictionResponse(symbol=utils.normalize_symbol(symbol), forecast_days=days, predictions=predictions)

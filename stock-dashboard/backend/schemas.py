import datetime as dt

from pydantic import BaseModel, ConfigDict, Field


class CompanyListResponse(BaseModel):
    companies: list[str]


class StockDataPoint(BaseModel):
    date: dt.date
    symbol: str
    open: float
    close: float
    high: float
    low: float
    volume: int
    daily_return: float
    moving_avg_7: float
    volatility: float


class StockHistoryResponse(BaseModel):
    symbol: str
    range_days: int
    data: list[StockDataPoint]


class SummaryResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    symbol: str
    week_52_high: float = Field(serialization_alias="52_week_high")
    week_52_low: float = Field(serialization_alias="52_week_low")
    average_close: float
    latest_close: float
    latest_return: float


class CompareStockMetrics(BaseModel):
    symbol: str
    average_return: float
    volatility: float
    latest_close: float


class CompareResponse(BaseModel):
    primary: CompareStockMetrics
    secondary: CompareStockMetrics


class TopMoverItem(BaseModel):
    symbol: str
    latest_return: float
    latest_close: float


class TopMoversResponse(BaseModel):
    gainers: list[TopMoverItem]
    losers: list[TopMoverItem]


class PredictionPoint(BaseModel):
    date: dt.date
    predicted_close: float


class PredictionResponse(BaseModel):
    symbol: str
    forecast_days: int
    predictions: list[PredictionPoint]


class HealthResponse(BaseModel):
    status: str

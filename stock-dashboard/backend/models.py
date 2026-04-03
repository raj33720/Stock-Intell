from sqlalchemy import Column, Date, Float, Integer, String, UniqueConstraint

from backend.database import Base


class Stock(Base):
    __tablename__ = "stocks"
    __table_args__ = (UniqueConstraint("symbol", "date", name="uq_stock_symbol_date"),)

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, index=True, nullable=False)
    date = Column(Date, index=True, nullable=False)
    open = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    volume = Column(Integer, nullable=False)
    daily_return = Column(Float, nullable=False)
    moving_avg_7 = Column(Float, nullable=False)

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend import crud, schemas, utils
from backend.database import Base, engine, get_db


PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    utils.seed_database_from_csv()
    yield


app = FastAPI(
    title="Stock Data Intelligence Dashboard",
    description="FastAPI service for Indian stock analytics, comparisons, and lightweight forecasting.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", include_in_schema=False)
def serve_frontend() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/style.css", include_in_schema=False)
def serve_styles() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "style.css", media_type="text/css")


@app.get("/script.js", include_in_schema=False)
def serve_script() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "script.js", media_type="application/javascript")


@app.get("/health", response_model=schemas.HealthResponse, tags=["system"])
def healthcheck() -> schemas.HealthResponse:
    return schemas.HealthResponse(status="ok")


@app.get("/companies", response_model=schemas.CompanyListResponse, tags=["stocks"])
def list_companies(db: Session = Depends(get_db)) -> schemas.CompanyListResponse:
    return crud.get_companies(db)


@app.get("/data/{symbol}", response_model=schemas.StockHistoryResponse, tags=["stocks"])
def stock_history(
    symbol: str,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> schemas.StockHistoryResponse:
    try:
        return crud.get_stock_history(db, symbol, days)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/summary/{symbol}", response_model=schemas.SummaryResponse, tags=["stocks"])
def stock_summary(symbol: str, db: Session = Depends(get_db)) -> schemas.SummaryResponse:
    try:
        return crud.get_stock_summary(db, symbol)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/compare", response_model=schemas.CompareResponse, tags=["analytics"])
def compare_symbols(
    symbol1: str = Query(..., min_length=1),
    symbol2: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
) -> schemas.CompareResponse:
    try:
        return crud.compare_stocks(db, symbol1, symbol2)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/top-movers", response_model=schemas.TopMoversResponse, tags=["analytics"])
def top_movers(
    limit: int = Query(5, ge=1, le=10),
    db: Session = Depends(get_db),
) -> schemas.TopMoversResponse:
    return crud.get_top_movers(db, limit)


@app.get("/predict/{symbol}", response_model=schemas.PredictionResponse, tags=["analytics"])
def predict_symbol(
    symbol: str,
    days: int = Query(5, ge=1, le=10),
    db: Session = Depends(get_db),
) -> schemas.PredictionResponse:
    try:
        return crud.predict_stock(db, symbol, days)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)

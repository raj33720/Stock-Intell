# Stock Data Intelligence Dashboard

## Project Overview

Stock Data Intelligence Dashboard is a production-ready FastAPI project focused on Indian equities. It uses yfinance, SQLite, Pandas, NumPy, and Chart.js to download, clean, store, and visualize stock data for 5 NSE-listed companies.

The default companies are:

- INFY
- TCS
- RELIANCE
- HDFCBANK
- ICICIBANK

The default download window is January 1, 2024 through January 1, 2025.

## Project Structure

```text
stock-dashboard/
|
├── backend/
│   ├── __init__.py
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── crud.py
│   ├── utils.py
│   └── data/
│       └── stocks.csv
|
├── frontend/
│   ├── index.html
│   ├── script.js
│   └── style.css
|
├── requirements.txt
└── README.md
```

## Features

- yfinance-based Indian stock data collection
- Cleaned CSV with derived metrics saved in `backend/data/stocks.csv`
- FastAPI backend with Swagger UI
- SQLite persistence for processed records
- Company list, summary, comparison, and prediction APIs
- Chart.js dashboard with 30-day and 90-day views
- Top gainers and losers panel
- 5-day linear regression prediction

## Data Processing Flow

The backend follows the same flow you requested for the assignment:

1. Download 1 year of data from yfinance for 5 Indian NSE stocks
2. Convert the date column to datetime
3. Forward-fill missing values
4. Rename columns to:
   - `date`
   - `open`
   - `close`
   - `high`
   - `low`
   - `volume`
5. Compute:
   - `daily_return = (close - open) / open`
   - `moving_avg_7 = 7-day rolling average`
   - `52_week_high = rolling 52-week high using close`
   - `52_week_low = rolling 52-week low using close`
   - `volatility = 7-day rolling standard deviation of returns`
6. Save the cleaned result to CSV and store the required fields in SQLite

## Database

SQLite is used for portability and simplicity. The table matches the assignment requirement:

```sql
stocks (
    id INTEGER PRIMARY KEY,
    symbol TEXT,
    date DATE,
    open FLOAT,
    close FLOAT,
    high FLOAT,
    low FLOAT,
    volume INTEGER,
    daily_return FLOAT,
    moving_avg_7 FLOAT
)
```

The database file is created automatically at:

```text
backend/stock_dashboard.db
```

## API Endpoints

After starting the backend, Swagger UI is available at:

```text
http://127.0.0.1:8000/docs
```

Available endpoints:

- `GET /health`
- `GET /companies`
- `GET /data/{symbol}?days=30`
- `GET /summary/{symbol}`
- `GET /compare?symbol1=INFY&symbol2=TCS`
- `GET /top-movers?limit=5`
- `GET /predict/{symbol}?days=5`

## Setup Steps

1. Create and activate a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Start the FastAPI backend from the `stock-dashboard` folder:

```bash
uvicorn backend.main:app --reload
```

4. Open the app:

- Dashboard UI: `http://127.0.0.1:8000/`
- Swagger docs: `http://127.0.0.1:8000/docs`

## How the Frontend Works

The frontend is served directly by FastAPI:

- `frontend/index.html` provides the dashboard layout
- `frontend/script.js` fetches backend APIs and updates the chart and metric cards
- `frontend/style.css` contains the responsive styling

If you open the HTML file directly from disk, the frontend automatically uses `http://127.0.0.1:8000` as the API base.

## Refreshing the Dataset

The app uses these default NSE symbols in `backend/utils.py`:

- `INFY.NS`
- `TCS.NS`
- `RELIANCE.NS`
- `HDFCBANK.NS`
- `ICICIBANK.NS`

To regenerate the CSV with yfinance, run Python and call:

```python
from backend.utils import refresh_csv_from_yfinance

refresh_csv_from_yfinance()
```

This downloads data for January 1, 2024 through January 1, 2025 and rewrites `backend/data/stocks.csv`.

## Notes

- The included prediction uses simple linear regression and is intended for demonstration only
- Summary 52-week high and low are based on close prices to match your requested workflow
- The 5th company, `ICICIBANK`, was added because you asked for 5 Indian companies and listed 4 explicitly



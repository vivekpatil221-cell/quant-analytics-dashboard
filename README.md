Real-Time Quant Analytics Dashboard

Overview
A real-time research-oriented analytics platform designed for statistical arbitrage, market microstructure analysis, and liquidity-aware signal diagnostics using live crypto futures data.

This application integrates live market ingestion, time-series resampling, quantitative analytics, and an interactive dashboard for exploratory trading research.

---

System Overview

The system follows a modular, layered architecture:

- Market Data Ingestion: Asynchronous WebSocket client consuming live trade data
- Storage Layer: Time-series persistence using SQLite
- Analytics Layer: Statistical computations on resampled bars
- Frontend Layer: Interactive Streamlit dashboard for visualization and analysis

---

Setup Instructions

1) Clone Repository

git clone https://github.com/yourusername/quant-analytics-dashboard.git
cd quant-analytics-dashboard
2) Create Virtual Environment

python -m venv myenv
myenv\Scripts\activate   # Windows

3) Install Dependencies

pip install -r requirements.txt

4️) Start Data Ingestion

python data_ingestion/binance_ws.py

5️) Launch Dashboard

streamlit run app.py

## Dependencies
Key libraries used in the project:

streamlit – Interactive dashboard

pandas – Time-series manipulation

numpy – Numerical operations

statsmodels – Statistical tests (ADF)

sqlalchemy – Database ORM

websockets / asyncio – Real-time data ingestion

plotly – Interactive visualizations

## Methodology
Market Data Processing
Live trade ticks are ingested via Binance Futures WebSocket streams

Trades are persisted with timestamp, price, and quantity

Raw ticks are resampled into configurable bars:

1s, 1m, 5m

Each bar contains:

Last traded price

Total traded volume

Trade count (liquidity proxy)

## Analytics Explained
1️) Spread Construction
A linear spread is computed using a dynamically estimated hedge ratio:


Spread = Price_A − β × Price_B
Where β is estimated via rolling regression.

2️) Z-Score Monitoring
The spread is standardized using rolling statistics:


Z = (Spread − Mean) / StdDev
Used for:

Mean-reversion diagnostics

Entry/exit signal research

A live Z-score is computed using the latest tick prices relative to historical bar-based spreads.

3️) Stationarity Test (ADF)
The Augmented Dickey-Fuller (ADF) test is applied to the spread to assess:

Whether the spread is mean-reverting

Suitability for statistical arbitrage strategies

  Why ADF is not shown for 1s timeframe
ADF requires a minimum sample size to produce statistically meaningful results
1-second bars accumulate limited historical depth in real time
Running ADF on very short, noisy series leads to unstable and misleading results
Therefore:

ADF is automatically disabled or delayed for 1s

Enabled for 1m and 5m once sufficient data is available

4️) Rolling Return Correlation
Rolling correlation is computed on bar-level price returns, not raw prices to ensure:
 Scale invariance
 Meaningful co-movement measurement
Correlation is displayed only for 1m and 5m timeframes

5️) Liquidity Diagnostics
Liquidity is measured using:

Bar Volume (sum of traded quantity)

Trade Count (number of executions per bar)

These metrics help:

Filter low-liquidity regimes

Avoid false signals during thin trading conditions

## Alerts
Z-Score Alerts:
The dashboard supports threshold-based Z-score alerts to highlight statistically extreme deviations in the spread.
Users can configure a Z-score threshold (e.g. ±2.0)
Alerts trigger when the live Z-score crosses the threshold
Designed for:Mean-reversion signal validation
             Monitoring spread dislocations in real time
             Z-score alerts are computed using:
             Live tick prices for responsiveness
             Bar-based rolling statistics for stability
This hybrid approach balances low-latency monitoring with robust statistical grounding.

Liquidity Alerts:
Liquidity diagnostics are integrated to prevent signal generation in low-quality market conditions.
The system monitors:Bar Volume (sum of traded quantity)
                    Trade Count (number of executions per bar)
                    Users can define minimum liquidity thresholds:
                    Minimum volume per bar
                    Minimum trade count per bar
If liquidity conditions fall below thresholds:
Visual warnings are shown on the dashboard
Signals are flagged as unreliable
This helps traders:
Avoid false signals during thin or illiquid markets
Maintain execution realism for statistical strategies

## Data Export
The dashboard allows downloading:

Resampled bar data (price, volume, trade count)

Spread series
Liquidity metrics

Exports are provided in CSV format for offline research and backtesting.

## AI Usage & Transparency
AI-assisted tools were used as a development aid, primarily for:

Code refactoring suggestions

Error diagnosis and debugging guidance

Improving documentation clarity and structure

All architectural decisions, analytical logic, and implementation choices were reviewed and adapted manually to ensure correctness, domain relevance, and original understanding.

AI tools were used as a supportive coding assistant, not as an automated code generator.


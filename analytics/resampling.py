import pandas as pd
from sqlalchemy import select
from storage.database import SessionLocal, Tick
from datetime import datetime, timedelta, timezone

FREQ_MAP = {
    "1s": "1s",
    "1m": "1min",
    "5m": "5min"
}
LOOKBACK_MINUTES = {
    "1s": 10,    # last 10 minutes
    "1m": 180,   # last 3 hours
    "5m": 720    # last 12 hours
}

def get_resampled_bars(symbol: str, timeframe: str) -> pd.DataFrame:
    """
    Returns resampled OHLC-style bars with:
    - price       : last traded price per bar
    - volume      : total traded quantity per bar
    - trade_count : number of trades per bar

    Parameters
    ----------
    symbol : str
        Trading symbol (e.g., 'BTCUSDT')
    timeframe : str
        One of ['1s', '1m', '5m']
    """

    session = SessionLocal()
    lookback = (
        datetime.now(timezone.utc)
        .replace(tzinfo=None)
        - timedelta(minutes=LOOKBACK_MINUTES[timeframe])
    )
    query = (
        session.query(Tick.timestamp, Tick.price, Tick.qty)
        .filter(Tick.symbol == symbol)
        .filter(Tick.timestamp >= lookback)
        .order_by(Tick.timestamp)
    )


    # Fetch required tick data for symbol
    # query = (
    #     session.query(
    #         Tick.timestamp,
    #         Tick.price,
    #         Tick.qty
    #     )
    #     .filter(Tick.symbol == symbol)
    #     .order_by(Tick.timestamp)
    # )
#     lookback = datetime.now(timezone.utc) - timedelta(minutes=120)

#     query = (
#     session.query(Tick.timestamp, Tick.price, Tick.qty)
#     .filter(Tick.symbol == symbol)
#     .filter(Tick.timestamp >= lookback)
#     .order_by(Tick.timestamp)
# )

    df = pd.read_sql(query.statement, session.bind)
    session.close()

    # No data guard
    if df.empty:
        return pd.DataFrame()

    # Prepare datetime index
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df.set_index("timestamp", inplace=True)

    # Map timeframe to pandas frequency
    freq = FREQ_MAP.get(timeframe)
    if freq is None:
        raise ValueError(f"Unsupported timeframe: {timeframe}")

    #  Named aggregation (clean & safe)
    bars = (
        df.resample(freq)
        .agg(
            price=("price", "last"),
            volume=("qty", "sum"),
            trade_count=("qty", "count")
        )
        .dropna()
    )

    return bars


# bars_1s = get_resampled_bars("BTCUSDT", "1S")
# print(f"1 second bars : {bars_1s}")
# bars_1m = get_resampled_bars("BTCUSDT", "1T")
# print(f"1 minute bars : {bars_1m}")
# bars_5m = get_resampled_bars("BTCUSDT", "5T")
# print(f"5 minute bars : {bars_5m}")
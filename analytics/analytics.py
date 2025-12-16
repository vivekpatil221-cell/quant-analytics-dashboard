import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller
from analytics.resampling import get_resampled_bars
import numpy as np



# Price statistics

def compute_price_stats(bars: pd.DataFrame):
    returns = bars["price"].pct_change()
    return {
        "mean_price": bars["price"].mean(),
        "volatility": returns.std(),
        "mean_return": returns.mean()
    }



# Hedge ratio (OLS)

def compute_hedge_ratio(bars_a: pd.DataFrame, bars_b: pd.DataFrame):
    df = pd.concat(
        [bars_a["price"], bars_b["price"]],
        axis=1,
        join="inner"
    )
    df.columns = ["A", "B"]

    X = sm.add_constant(df["B"])
    y = df["A"]

    model = sm.OLS(y, X).fit()
    return model.params["B"]



# Bar-based spread series

def compute_spread(bars_a: pd.DataFrame, bars_b: pd.DataFrame, hedge_ratio: float):
    df = pd.concat(
        [bars_a["price"], bars_b["price"]],
        axis=1,
        join="inner"
    )
    df.columns = ["A", "B"]

    spread = df["A"] - hedge_ratio * df["B"]
    return spread



# Bar-based z-score (SLOW, bar-close)

def compute_bar_zscore(series: pd.Series, window: int = 20):
    mean = series.rolling(window).mean()
    std = series.rolling(window).std()
    return (series - mean) / std



# LIVE z-score (FAST, tick-driven)

def compute_live_zscore(
    latest_price_a: float,
    latest_price_b: float,
    hedge_ratio: float,
    spread_series: pd.Series,
    window: int = 20
):
    """
    Computes live z-score using:
    - bar-based mean/std
    - latest tick prices
    """

    if spread_series.empty:
        return None

    rolling_mean = spread_series.rolling(window).mean()
    rolling_std = spread_series.rolling(window).std()

    if rolling_mean.isna().all() or rolling_std.isna().all():
        return None

    mean = rolling_mean.iloc[-1]
    std = rolling_std.iloc[-1]

    if std == 0 or pd.isna(std):
        return None

    live_spread = latest_price_a - hedge_ratio * latest_price_b
    live_z = (live_spread - mean) / std

    return live_z



# Rolling correlation (bar-based)

# def compute_rolling_correlation(bars_a: pd.DataFrame, bars_b: pd.DataFrame, window: int = 20):
#     df = pd.concat(
#         [bars_a["price"], bars_b["price"]],
#         axis=1,
#         join="inner"
#     )
#     df.columns = ["A", "B"]

#     return df["A"].rolling(window).corr(df["B"])

def compute_rolling_correlation(bars_a, bars_b, window):
    returns_a = np.log(bars_a["price"]).diff()
    returns_b = np.log(bars_b["price"]).diff()

    corr = returns_a.rolling(window).corr(returns_b)
    return corr.dropna()

# ADF Test (manual / slow)

def run_adf_test(series: pd.Series, min_samples: int = 30):
    clean_series = series.dropna()

    if len(clean_series) < min_samples:
        return {
            "error": f"Not enough data for ADF test. Need at least {min_samples} points.",
            "sample_size": len(clean_series)
        }

    result = adfuller(clean_series)

    return {
        "adf_stat": result[0],
        "p_value": result[1],
        "critical_values": result[4],
        "sample_size": len(clean_series)
    }

def compute_liquidity_metrics(bars, window=20):
    return {
        "avg_volume": bars["volume"].rolling(window).mean(),
        "trade_count": bars["trades"].rolling(window).mean()
    }


bars_a = get_resampled_bars("BTCUSDT", "1s")
bars_b = get_resampled_bars("ETHUSDT", "1s")
beta = compute_hedge_ratio(bars_a, bars_b)
spread = compute_spread(bars_a, bars_b, beta)

# zscore = compute_zscore(spread, window=20)
# corr = compute_rolling_correlation(bars_a, bars_b, window=20)
adf = run_adf_test(spread)
print(adf)
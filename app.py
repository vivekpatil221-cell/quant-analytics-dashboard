import time
import datetime
import streamlit as st
from streamlit_autorefresh import st_autorefresh
import plotly.graph_objects as go
import pandas as pd

from storage.database import SessionLocal, Tick
from analytics.resampling import get_resampled_bars
from analytics.analytics import (
    compute_hedge_ratio,
    compute_spread,
    compute_live_zscore,
    compute_rolling_correlation,
    run_adf_test
)


# CACHE DB READS (ADD THIS BLOCK HERE)

@st.cache_data(ttl=30, show_spinner=False)
def cached_bars(symbol, timeframe):
    return get_resampled_bars(symbol, timeframe)

@st.cache_data(ttl=1, show_spinner=False)
def get_latest_tick_price(symbol):
    session = SessionLocal()
    price = (
        session.query(Tick.price)
        .filter(Tick.symbol == symbol)
        .order_by(Tick.timestamp.desc())
        .limit(1)
        .scalar()
    )
    session.close()
    return price
@st.cache_data(ttl=30)
def cached_hedge_ratio(bars_a, bars_b):
    return compute_hedge_ratio(bars_a, bars_b)


# Helper: latest tick price

# def get_latest_tick_price(symbol):
#     session = SessionLocal()
#     tick = (
#         session.query(Tick.price)
#         .filter(Tick.symbol == symbol)
#         .order_by(Tick.timestamp.desc())
#         .first()
#     )
#     session.close()
#     return tick[0] if tick else None



# Page config

st.set_page_config(page_title="Quant Analytics Dashboard", layout="wide")
st.title("📈 Real-Time Quant Analytics Dashboard")

st.caption(
    "This dashboard is designed for real-time statistical arbitrage research "
    "with integrated liquidity diagnostics and stationarity validation."
)


# Session state

if "adf_result" not in st.session_state:
    st.session_state["adf_result"] = None

if "last_adf_bar_time" not in st.session_state:
    st.session_state["last_adf_bar_time"] = None



# Sidebar Controls


st.sidebar.header("Controls")

symbol_a = st.sidebar.selectbox("Symbol A", ["BTCUSDT", "ETHUSDT"])
symbol_b = st.sidebar.selectbox("Symbol B", ["ETHUSDT", "BTCUSDT"])

timeframe = st.sidebar.selectbox(
    "Timeframe", ["1s", "1m", "5m"], index=1
)

rolling_window = st.sidebar.slider("Rolling Window", 10, 100, 20)
z_threshold = st.sidebar.slider("Z-Score Alert Threshold", 1.0, 3.0, 2.0)

# Liquidity Filter Controls

st.sidebar.subheader("Liquidity Filters")

min_avg_volume = st.sidebar.number_input(
    "Min Avg Volume (per bar)",
    min_value=0.0,
    value=100.0,
    step=50.0
)

min_avg_trades = st.sidebar.number_input(
    "Min Avg Trade Count",
    min_value=0,
    value=50,
    step=10
)

auto_refresh = st.sidebar.checkbox("Auto Refresh", value=True)




# Reduce UI refresh rate for high-frequency bars
FAST_REFRESH_MS = 1500 if timeframe == "1s" else 500
BAR_REFRESH_SEC = {"1s": 1, "1m": 60, "5m": 300}[timeframe]



# Auto refresh (FAST)

if auto_refresh and timeframe == "1s":
    st_autorefresh(interval=FAST_REFRESH_MS, key="fast_refresh")



# Bar refresh control (SLOW)

now = time.time()
last_bar_refresh = st.session_state.get("last_bar_refresh", 0)
update_bars = (now - last_bar_refresh) >= BAR_REFRESH_SEC

if update_bars or "bars_a" not in st.session_state:
    bars_a = cached_bars(symbol_a, timeframe)
    bars_b = cached_bars(symbol_b, timeframe)

    st.session_state["bars_a"] = bars_a
    st.session_state["bars_b"] = bars_b
    st.session_state["last_bar_refresh"] = now
else:
    bars_a = st.session_state["bars_a"]
    bars_b = st.session_state["bars_b"]
#  Limit history for 1s timeframe to avoid UI freeze
if timeframe == "1s":
    bars_a = bars_a.tail(500)
    bars_b = bars_b.tail(500)


if bars_a.empty or bars_b.empty:
    st.warning("Not enough data yet. Keep WebSocket running.")
    st.stop()


# Liquidity Metrics

avg_volume = bars_a["volume"].rolling(rolling_window).mean()
avg_trades = bars_a["trade_count"].rolling(rolling_window).mean()

latest_volume = avg_volume.iloc[-1]
latest_trades = avg_trades.iloc[-1]

liquidity_ok = (
    latest_volume >= min_avg_volume
    and latest_trades >= min_avg_trades
)



# Analytics

beta = cached_hedge_ratio(bars_a, bars_b)
spread_series = compute_spread(bars_a, bars_b, beta)

# Automatic ADF computation (only on NEW bar)

# Disable ADF for 1s timeframe (not statistically meaningful)
if timeframe == "1s":
    st.session_state["adf_result"] = {
        "error": "ADF test is disabled for 1s timeframe. Use 1m or 5m bars."
    }

else:
    latest_bar_time = spread_series.index[-1]

    # Minimum samples required per timeframe
    ADF_MIN_SAMPLES = {
        "1m": 30,   # 30 minutes
        "5m": 20    # ~100 minutes
    }[timeframe]

   
    if st.session_state["last_adf_bar_time"] != latest_bar_time:
        st.session_state["adf_result"] = run_adf_test(
            spread_series,
            min_samples=ADF_MIN_SAMPLES
        )
        st.session_state["last_adf_bar_time"] = latest_bar_time



latest_price_a = get_latest_tick_price(symbol_a)
latest_price_b = get_latest_tick_price(symbol_b)

live_z = compute_live_zscore(
    latest_price_a,
    latest_price_b,
    beta,
    spread_series,
    window=rolling_window
)

corr = None
if timeframe != "1s":
    corr = compute_rolling_correlation(bars_a, bars_b, rolling_window)

# Liquidity Status

st.markdown("<br><br>", unsafe_allow_html=True)
st.subheader("Liquidity Status")

col_l1, col_l2, col_l3 = st.columns(3)

col_l1.metric(
    "Avg Volume",
    f"{latest_volume:.2f}",
    help="Rolling average traded volume"
)

col_l2.metric(
    "Avg Trades",
    f"{latest_trades:.0f}",
    help="Rolling average trade count"
)

if liquidity_ok:
    col_l3.success("Liquidity: GOOD")
else:
    col_l3.warning("Liquidity: LOW")


# Live Z-Score Monitor

st.markdown("<br><br>", unsafe_allow_html=True)
st.subheader("Live Z-Score Monitor")

if live_z is not None:
    st.metric(
        label="Latest Z-Score",
        value=f"{live_z:.3f}",
        delta=f"Updated @ {datetime.datetime.now().strftime('%H:%M:%S.%f')[:-3]}"
    )

    # if live_z > z_threshold:
    #     st.error(f"🚨 Z-Score ABOVE threshold: {live_z:.2f}")
    # elif live_z < -z_threshold:
    #     st.error(f"🚨 Z-Score BELOW threshold: {live_z:.2f}")
    if abs(live_z) > z_threshold and liquidity_ok:
       st.error(f"🚨 VALID SIGNAL: Z-Score = {live_z:.2f}")
    elif abs(live_z) > z_threshold and not liquidity_ok:
       st.info("Z-Score breached but signal filtered due to LOW liquidity")

else:
    st.info("Waiting for sufficient data to compute live Z-score...")

st.markdown("<br><br>", unsafe_allow_html=True)


# Layout

col1, col2 = st.columns(2)

#  Prices
with col1:
    st.subheader("Synchronized Price Series")
    fig_price = go.Figure()
    fig_price.add_trace(go.Scatter(x=bars_a.index, y=bars_a["price"], name=symbol_a))
    fig_price.add_trace(go.Scatter(x=bars_b.index, y=bars_b["price"], name=symbol_b))
    fig_price.update_layout(height=400)
    st.plotly_chart(fig_price, use_container_width=True)

    st.caption(
        f"Price bars last updated at: "
        f"{time.strftime('%H:%M:%S', time.localtime(st.session_state['last_bar_refresh']))}"
    )

# Spread

with col2:
    st.subheader("Hedged Spread Time Series")
    fig_spread = go.Figure()
    fig_spread.add_trace(go.Scatter(x=spread_series.index, y=spread_series, name="Spread"))
    fig_spread.update_layout(height=400)
    st.plotly_chart(fig_spread, use_container_width=True)

#  Rolling Correlation
st.markdown("<br><br>", unsafe_allow_html=True)
if corr is not None:
    st.subheader("Rolling Return Correlation")

    fig_corr = go.Figure()
    fig_corr.add_trace(
        go.Scatter(x=corr.index, y=corr, name="Correlation")
    )
    fig_corr.update_layout(height=300)
    st.plotly_chart(fig_corr, use_container_width=True)
else:
    st.subheader("Rolling Price Correlation")
    st.info("Rolling correlation is disabled for 1s timeframe to maintain performance.")

st.markdown("<br><br>", unsafe_allow_html=True)
st.subheader("Liquidity Diagnostics")

fig_liq = go.Figure()

fig_liq.add_trace(go.Scatter(
    x=avg_volume.index,
    y=avg_volume,
    name="Rolling Average Volume"
))

fig_liq.add_trace(go.Scatter(
    x=avg_trades.index,
    y=avg_trades,
    name="Rolling Average Trade Count",
    yaxis="y2"
))

fig_liq.update_layout(
    height=300,
    yaxis2=dict(overlaying="y", side="right"),
    title="Liquidity Metrics Over Time"
)

st.plotly_chart(fig_liq, use_container_width=True)


# ADF Test Output (Persistent)

st.markdown("<br><br>", unsafe_allow_html=True)
st.subheader("Spread Stationarity Diagnostics (ADF Test)")

if st.session_state["adf_result"] is None:
    st.info("Waiting for sufficient bar data to compute ADF test.")

else:
    adf = st.session_state["adf_result"]

    if "error" in adf:
        st.warning(adf["error"])
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("ADF Statistic", f"{adf['adf_stat']:.4f}")
        c2.metric("p-value", f"{adf['p_value']:.4f}")
        c3.metric("Sample Size", adf["sample_size"])

        st.markdown("**Critical Values**")
        st.json(adf["critical_values"])


#  DATA EXPORT (Bars + Liquidity)

st.markdown("<br><br>", unsafe_allow_html=True)
st.subheader("Data Export")


bars_a_export = bars_a.reset_index().copy()
bars_a_export["symbol"] = symbol_a

bars_b_export = bars_b.reset_index().copy()
bars_b_export["symbol"] = symbol_b


liquidity_export = (
    pd.concat(
        [
            bars_a_export[["timestamp", "symbol", "volume", "trade_count"]],
            bars_b_export[["timestamp", "symbol", "volume", "trade_count"]],
        ],
        ignore_index=True,
    )
    .sort_values("timestamp")
)


full_export = (
    pd.concat([bars_a_export, bars_b_export], ignore_index=True)
    .sort_values("timestamp")
)


col_d1, col_d2 = st.columns(2)

with col_d1:
    st.download_button(
        label=f"⬇️ Download {symbol_a} Bar Data",
        data=bars_a_export.to_csv(index=False),
        file_name=f"{symbol_a}_{timeframe}_bars.csv",
        mime="text/csv",
    )

    st.download_button(
        label="⬇️ Download Liquidity Metrics (BTCUSDT and ETHUSDT)",
        data=liquidity_export.to_csv(index=False),
        file_name=f"liquidity_metrics_{timeframe}.csv",
        mime="text/csv",
    )

with col_d2:
    st.download_button(
        label=f"⬇️ Download {symbol_b} Bar Data",
        data=bars_b_export.to_csv(index=False),
        file_name=f"{symbol_b}_{timeframe}_bars.csv",
        mime="text/csv",
    )

    st.download_button(
        label="⬇️ Download Full Market Dataset",
        data=full_export.to_csv(index=False),
        file_name=f"full_market_data_{timeframe}.csv",
        mime="text/csv",
    )

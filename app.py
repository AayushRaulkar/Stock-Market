import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(page_title="Real-Time Stock Dashboard", page_icon="📈", layout="wide")

DEFAULT_SYMBOLS = ["AAPL", "MSFT", "NVDA", "TSLA", "AMZN"]


@st.cache_data(show_spinner=False, ttl=300)
def fetch_stock_data(symbol: str, range_label: str = "1mo") -> pd.DataFrame:
    period_map = {
        "1W": "1wk",
        "1M": "1mo",
        "3M": "3mo",
        "1Y": "1y",
    }
    period = period_map.get(range_label, "1mo")

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {"interval": "1d", "range": period}
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        response = requests.get(url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        payload = response.json()
        result = payload["chart"]["result"][0]
        timestamps = result["timestamp"]
        quotes = result["indicators"]["quote"][0]

        df = pd.DataFrame(
            {
                "Date": pd.to_datetime(timestamps, unit="s"),
                "Open": quotes.get("open", []),
                "High": quotes.get("high", []),
                "Low": quotes.get("low", []),
                "Close": quotes.get("close", []),
                "Volume": quotes.get("volume", []),
            }
        ).dropna(subset=["Close"])
        df["Symbol"] = symbol
        return df
    except Exception:
        return build_demo_frame(symbol)


def build_demo_frame(symbol: str) -> pd.DataFrame:
    dates = pd.date_range(end=pd.Timestamp.today(), periods=30, freq="D")
    base = 100 + (abs(hash(symbol)) % 50)
    closes = []
    open_prices = []
    for index, _ in enumerate(dates):
        drift = index * 0.8 + (abs(hash(symbol + str(index))) % 7)
        price = base + drift
        closes.append(round(price, 2))
        open_prices.append(round(price - 1.5, 2))

    df = pd.DataFrame(
        {
            "Date": dates,
            "Open": open_prices,
            "High": [round(c + 1.2, 2) for c in closes],
            "Low": [round(c - 1.2, 2) for c in closes],
            "Close": closes,
            "Volume": [500000 + index * 2000 for index in range(len(dates))],
        }
    )
    df["Symbol"] = symbol
    return df


def build_metrics(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["Symbol", "Price", "Change", "Change %", "Volume"])

    latest = df.iloc[-1]
    previous = df.iloc[-2] if len(df) > 1 else latest
    change = latest["Close"] - previous["Close"]
    change_pct = (change / previous["Close"]) * 100 if previous["Close"] else 0

    return pd.DataFrame(
        [
            {
                "Symbol": latest["Symbol"],
                "Price": round(float(latest["Close"]), 2),
                "Change": round(float(change), 2),
                "Change %": round(float(change_pct), 2),
                "Volume": int(latest["Volume"]),
            }
        ]
    )


st.title("📈 Real-Time Stock Market Dashboard")
st.caption("Track live stock performance with interactive charts and financial indicators.")

with st.sidebar:
    st.header("Controls")
    selected_symbols = st.multiselect(
        "Select stocks",
        DEFAULT_SYMBOLS,
        default=["AAPL", "MSFT"],
    )
    range_label = st.selectbox("Time range", ["1W", "1M", "3M", "1Y"], index=1)
    refresh = st.button("Refresh data")
    if refresh:
        st.cache_data.clear()

if not selected_symbols:
    st.info("Choose at least one stock to display the dashboard.")
    st.stop()

with st.spinner("Fetching market data..."):
    stock_frames = {symbol: fetch_stock_data(symbol, range_label) for symbol in selected_symbols}

summary = pd.concat([build_metrics(frame) for frame in stock_frames.values()], ignore_index=True)
st.subheader("Snapshot")
st.dataframe(summary, use_container_width=True, hide_index=True)

col1, col2 = st.columns([2, 1])
with col1:
    primary = selected_symbols[0]
    primary_frame = stock_frames[primary]
    candlestick = go.Figure(
        data=[
            go.Candlestick(
                x=primary_frame["Date"],
                open=primary_frame["Open"],
                high=primary_frame["High"],
                low=primary_frame["Low"],
                close=primary_frame["Close"],
                name=primary,
            )
        ]
    )
    candlestick.update_layout(
        title=f"{primary} Candlestick Chart",
        xaxis_title="Date",
        yaxis_title="Price",
        template="plotly_white",
    )
    st.plotly_chart(candlestick, use_container_width=True)

with col2:
    compare_df = pd.concat(stock_frames.values(), ignore_index=True)
    line_chart = px.line(
        compare_df,
        x="Date",
        y="Close",
        color="Symbol",
        title="Closing Prices Comparison",
        labels={"Close": "Price", "Date": "Date"},
    )
    line_chart.update_layout(template="plotly_white")
    st.plotly_chart(line_chart, use_container_width=True)

st.subheader("Recent Performance")
for symbol, frame in stock_frames.items():
    with st.expander(symbol):
        st.dataframe(frame.tail(8).reset_index(drop=True), use_container_width=True)

st.caption("Data is sourced from Yahoo Finance and will fall back to demo data when the API is unavailable.")

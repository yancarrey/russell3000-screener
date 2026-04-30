import streamlit as st
import pandas as pd
import sqlite3
import numpy as np
from ta.trend import MACD
from ta.volatility import BollingerBands
import os
import gdown

st.set_page_config(page_title="Pro选股器-罗素3000", layout="wide")
st.title("你的Pro选股器 - 罗素3000 + ETF")
st.caption("数据每日更新 | 延迟15分钟 | 策略仅供研究")

N = st.sidebar.slider("BOLL-N周期", 5, 50, 20)

# ========== 1. 自动从Google Drive下载数据库 ==========
@st.cache_resource
def get_conn():
    DB_PATH = 'stock_data.db'
    if not os.path.exists(DB_PATH):
        # GDRIVE_FILE_ID 需要你等下填到Streamlit Secrets里
        gdrive_id = st.secrets["GDRIVE_FILE_ID"] 
        url = f"https://drive.google.com/uc?id={gdrive_id}"
        with st.spinner('首次启动，正在同步最新数据库...约3秒'):
            gdown.download(url, DB_PATH, quiet=False)
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def get_data(ticker):
    conn = get_conn()
    df = pd.read_sql(f"SELECT * FROM ohlcv WHERE ticker='{ticker.upper()}' ORDER BY date", conn, parse_dates=['date'])
    if df.empty:
        return df
    df.set_index('date', inplace=True)
    return df

# ========== 2. 你的通达信转Python策略 ==========
def tdx_signal(df):
    C, H, L, O, V = df['Close'], df['High'], df['Low'], df['Open'], df['Volume']
    VAL1 = (H - L) / C.shift(1) * 100
    VAL2 = (VAL1.shift(1) + VAL1.shift(2) + VAL1.shift(3)) / 3
    VAL4 = (H - L) / C.shift(1) * 100
    VAL5 = (VAL4.shift(1) + VAL4.shift(2) + VAL4.shift(3)) / 3
    MIDA = C.rolling(N).mean()
    VART1 = (C - MIDA) ** 2
    VART2 = VART1.rolling(N).mean()
    VART3 = np.sqrt(VART2)
    UPPERA = MIDA + VART3
    LOWERA = MIDA - VART3
    UB = UPPERA.shift(1)
    LB = LOWERA.shift(1)
    bb = BollingerBands(C, window=20, window_dev=2)
    UB2 = bb.bollinger_hband()
    LB2 = bb.bollinger_lband()
    BOLL = bb.bollinger_mavg()
    MM = C.ewm(span=20).mean()
    MOVAVG = ((H + L + C) / 3).rolling(39).mean()
    UP = (H * (1 + 2 * (((H - L) / ((H + L) / 2)) * 1000 * 0.001))).rolling(20).mean()
    主升线 = MOVAVG + (H - L).rolling(39).mean()
    持股线 = C.ewm(span=7).mean()
    季度线 = C.rolling(55).mean()
    波动线 = H.rolling(20).max() - (H - L).rolling(10).mean()
    卖出线 = L.rolling(20).min() + (H - L).rolling(10).mean()
    DP = (H * (1 - 2 * (((H - L) / ((H + L) / 2)) * 1000 * 0.001))).rolling(20).mean()
    macd_ind = MACD(C)
    macd_diff = macd_ind.macd_diff()
    涨幅条件 = (C < C.shift(1) * 1.085) & (C > C.shift(1) * 1.01)
    TJ1 = (abs(macd_diff).rolling(3).apply(lambda x: (x <= 0.15).sum(), raw=True) >= 1) & (C == H.rolling(17).max()) & ((UB2 - LB2).rolling(18).apply(lambda x: (x == x.min()).sum(), raw=True) >= 2) & 涨幅条件
    TJ2 = (C.rolling(18).apply(lambda x: (x == x.max()).sum(), raw=True) == 1) & (C > C.shift(1)) & (abs(macd_diff) <= 0.15) & ((UB2 - LB2).rolling(18).apply(lambda x: (x == x.min()).sum(), raw=True) >= 2) & 涨幅条件
    TJ3 = ((UB2 - LB2).rolling(20).apply(lambda x: (x == x.min()).sum(), raw=True) >= 3) & (C == C.rolling(3).max()) & (C.rolling(18).apply(lambda x: (x == x.max()).sum(), raw=True) == 1) & (C > C.shift(1)) & 涨幅条件
    TJ4 = ((UB - LB).rolling(20).apply(lambda x: (x == x.min()).sum(), raw=True) >= 3) & (C == C.rolling(3).max()) & (C.rolling(18).apply(lambda x: (x == x.max()).sum(), raw=True) == 1) & (C > C.shift(1)) & 涨幅条件
    TJ5 = ((UB2 - LB2).rolling(15).apply(lambda x: (x == x.min()).sum(), raw=True) >= 3) & (C > C.shift(1)) & ((H >= UB).rolling(6).sum() >= 4) & (abs(macd_diff) <= 0.15) & (C.rolling(18).apply(lambda x: (x == x.max()).sum(), raw=True) <= 2) & (V >= V.rolling(50).mean()) & (V <= V.rolling(20).max() * 3) & 涨幅条件
    TJ6 = ((UB2 - LB2).rolling(18).apply(lambda x: (x == x.min()).sum(), raw=True) >= 2) & (H.rolling(18).apply(lambda x: (x == x.max()).sum(), raw=True) == 0) & (C == C.rolling(5).max()) & (C > C.shift(1)) & (abs(macd_diff) <= 0.15) & (H >= 波动线) & ((L == L.rolling(5).min()).rolling(3).sum() > 0) & (V >= V.rolling(50).mean()) & (V <= V.rolling(20).max() * 3) & 涨幅条件
    TJ7 = ((UB - LB).rolling(15).apply(lambda x: (x == x.min()).sum(), raw=True) >= 3) & (C > C.shift(1)) & ((H >= UB).rolling(6).sum() >= 4) & (abs(macd_diff) <= 0.15) & (C.rolling(18).apply(lambda x: (x == x.max()).sum(), raw=True) <= 2) & (V >= V.rolling(50).mean()) & (V <= V.rolling(20).max() * 3) & 涨幅条件
    TJ8 = ((UB - LB).rolling(18).apply(lambda x: (x == x.min()).sum(), raw=True) >= 2) & (H.rolling(18).apply(lambda x: (x == x.max()).sum(), raw=True) == 0) & (C == C.rolling(5).max()) & (C > C.shift(1)) & (abs(macd_diff) <= 0.15) & (H >= 波动线) & ((L == L.rolling(5).min()).rolling(3).sum() > 0) & (V >= V.rolling(50).mean()) & (V <= V.rolling(20).max() * 3) & 涨幅条件
    TJ9 = (V <= V.shift(1)) & (C > C.shift(1)) & (C.shift(1) >= C.shift(2)) & (H.shift(1) >= UB) & (C >= UB) & 涨幅条件
    TJ10 = (V <= V.shift(1)) & (C > C.shift(1)) & (C.shift(1) >= C.shift(2)) & (H.shift(1) >= UB2) & (H >= UB2) & 涨幅条件
    TJ11 = (C.rolling(18).apply(lambda x: (x == x.max()).sum(), raw=True) == 1) & (C > C.shift(1)) & (C == C.rolling(3).max()) & (abs(macd_diff) <= 0.15) & 涨幅条件
    signal = TJ1 | TJ2 | TJ3 | TJ4 | TJ5 | TJ6 | TJ7 | TJ8 | TJ9 | TJ10 | TJ11
    return signal.fillna(False)

# ========== 3. 页面交互 ==========
ticker = st.text_input("输入股票/ETF代码，如 AAPL 或 SOXX", "MRVL").upper()
if st.button("单只测试"):
    df = get_data(ticker)
    if not df.empty:
        df['Signal'] = tdx_signal(df)
        st.line_chart(df['Close'])
        st.write("最近5天：", df[['Close', 'Signal']].tail())
        if df['Signal'].iloc[-1]:
            st.success(f"{ticker} 今日触发买入信号！⭐")
        else:
            st.warning("今日未触发")
    else:
        st.error("数据库暂无此票。凌晨4点自动更新后可查。")

st.divider()
st.subheader("板块强度监测")
col1, col2, col3 = st.columns(3)
for name, code in [("半导体ETF", "SOXX"), ("纳指100ETF", "QQQ"), ("标普500ETF", "SPY")]:
    df = get_data(code)
    if not df.empty:
        change = (df['Close'].iloc[-1] / df['Close'].iloc[-5] - 1) * 100
        col1.metric(name, f"${df['Close'].iloc[-1]:.2f}", f"{change:.1f}% 5日")

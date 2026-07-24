import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import yfinance as yf
from datetime import datetime
import time

# =========================================================
# PAGE CONFIG
# =========================================================
st.set_page_config(
    page_title="📊 Portfolio Tracker & Signal Validator",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =========================================================
# CSS SAMA SEPERTI SEBELUMNYA (bisa di-copy atau di-singkat)
# =========================================================
st.markdown("""
<style>
    .stApp { background: #0a0a1a; }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #111827, #0b1220);
        border: 1px solid #1e293b;
        border-radius: 16px;
        padding: 16px;
        box-shadow: 0 4px 20px rgba(0,255,255,0.05);
    }
    .signal-buy { color: #00ff88; font-weight: 700; }
    .signal-sell { color: #ff3b5c; font-weight: 700; }
    .signal-wait { color: #ffaa00; font-weight: 700; }
    .stButton > button {
        background: linear-gradient(145deg, #00ff88, #00cc66);
        color: #000;
        font-weight: 700;
        border: none;
        border-radius: 10px;
        padding: 10px 24px;
    }
</style>
""", unsafe_allow_html=True)

# =========================================================
# SESSION STATE UNTUK POSISI
# =========================================================
if "portfolio" not in st.session_state:
    st.session_state.portfolio = {}  # symbol -> {entry_price, qty, entry_time, signal, sl, tp}

# =========================================================
# FUNGSI AMBIL DATA REAL-TIME
# =========================================================
@st.cache_data(ttl=10)
def get_realtime_data(symbol):
    try:
        ticker = yf.Ticker(f"{symbol}-USD")
        df = ticker.history(period="1d", interval="5m")
        if df.empty:
            return None
        last = df.iloc[-1]
        return {
            "price": last["Close"],
            "volume": last["Volume"],
            "high": df["High"].max(),
            "low": df["Low"].min(),
            "change_24h": ((last["Close"] - df.iloc[0]["Close"]) / df.iloc[0]["Close"]) * 100,
            "volume_avg": df["Volume"].rolling(5).mean().iloc[-1]
        }
    except:
        return None

# =========================================================
# FUNGSI ANALISIS SINYAL (sederhana, mirip dengan kode utama)
# =========================================================
def analyze_signal(symbol, price):
    # Ambil data historis untuk indikator
    try:
        df = yf.download(f"{symbol}-USD", period="2d", interval="15m", progress=False)
        if df.empty:
            return {"signal": "NEUTRAL", "reason": "No data"}
        # EMA 20 & 50
        ema20 = df["Close"].ewm(span=20).mean().iloc[-1]
        ema50 = df["Close"].ewm(span=50).mean().iloc[-1]
        # RSI
        delta = df["Close"].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.rolling(14).mean().iloc[-1]
        avg_loss = loss.rolling(14).mean().iloc[-1]
        rsi = 50 if avg_loss == 0 else 100 - (100 / (1 + avg_gain/avg_loss))
        # Sinyal
        if price > ema20 and ema20 > ema50 and rsi < 70:
            signal = "BUY"
            reason = "Uptrend + RSI sehat"
        elif price < ema20 and ema20 < ema50 and rsi > 30:
            signal = "SELL"
            reason = "Downtrend + RSI sehat"
        else:
            signal = "HOLD"
            reason = "Sideways / tidak jelas"
        return {"signal": signal, "reason": reason, "rsi": rsi, "ema20": ema20, "ema50": ema50}
    except:
        return {"signal": "ERROR", "reason": "Gagal analisis"}

# =========================================================
# SIDEBAR
# =========================================================
with st.sidebar:
    st.header("📋 Manajemen Portofolio")
    
    # Tambah posisi manual
    st.subheader("➕ Tambah Posisi")
    col1, col2 = st.columns(2)
    with col1:
        new_symbol = st.text_input("Symbol", "BTC").upper()
    with col2:
        new_qty = st.number_input("Qty", min_value=0.0001, value=0.01, step=0.001, format="%.4f")
    
    entry_price = st.number_input("Entry Price (USD)", min_value=0.01, value=50000.0, step=100.0)
    
    if st.button("✅ Entry Posisi", use_container_width=True):
        if new_symbol in st.session_state.portfolio:
            st.warning(f"{new_symbol} sudah ada di portofolio!")
        else:
            # Coba ambil harga real-time untuk validasi
            data = get_realtime_data(new_symbol)
            if data:
                st.session_state.portfolio[new_symbol] = {
                    "entry_price": entry_price,
                    "qty": new_qty,
                    "entry_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "signal": "MANUAL",
                    "sl": entry_price * 0.95,  # default 5% SL
                    "tp": entry_price * 1.10,   # default 10% TP
                }
                st.success(f"✅ {new_symbol} ditambahkan ke portofolio!")
                st.rerun()
            else:
                st.error(f"❌ Gagal ambil data untuk {new_symbol}")

    st.divider()
    
    # Daftar posisi
    st.subheader("📊 Posisi Aktif")
    if st.session_state.portfolio:
        for sym in list(st.session_state.portfolio.keys()):
            col1, col2 = st.columns([3, 1])
            with col1:
                st.write(f"**{sym}**")
            with col2:
                if st.button("✕", key=f"del_{sym}"):
                    del st.session_state.portfolio[sym]
                    st.rerun()
    else:
        st.info("Belum ada posisi")

# =========================================================
# MAIN DASHBOARD
# =========================================================
st.title("📊 Portfolio Tracker & Signal Validator")
st.caption("Pantau posisi aktif, volume real-time, dan validasi sinyal")

# Auto-refresh setiap 10 detik
st_autorefresh(interval=10000, key="refresh_portfolio")

# =========================================================
# TAMPILAN PORTOFOLIO
# =========================================================
if not st.session_state.portfolio:
    st.info("💡 Belum ada posisi. Tambahkan melalui sidebar.")
    st.stop()

# Kumpulkan data untuk semua posisi
portfolio_data = []
total_pnl = 0
total_invested = 0

for symbol, pos in st.session_state.portfolio.items():
    data = get_realtime_data(symbol)
    if data:
        current_price = data["price"]
        entry = pos["entry_price"]
        qty = pos["qty"]
        pnl = (current_price - entry) * qty
        pnl_pct = ((current_price / entry) - 1) * 100
        total_pnl += pnl
        total_invested += entry * qty

        # Analisis sinyal terbaru
        analysis = analyze_signal(symbol, current_price)

        portfolio_data.append({
            "Symbol": symbol,
            "Qty": qty,
            "Entry": entry,
            "Current": current_price,
            "P&L": pnl,
            "P&L %": pnl_pct,
            "Volume": data["volume"],
            "Volume Avg 5m": data["volume_avg"],
            "Signal": analysis["signal"],
            "Reason": analysis["reason"],
            "RSI": analysis.get("rsi", 0),
            "EMA20": analysis.get("ema20", 0),
            "EMA50": analysis.get("ema50", 0),
            "SL": pos.get("sl", 0),
            "TP": pos.get("tp", 0),
        })

df = pd.DataFrame(portfolio_data)

# =========================================================
# METRIK TOTAL
# =========================================================
col1, col2, col3, col4 = st.columns(4)
col1.metric("💰 Total Invested", f"${total_invested:,.2f}")
col2.metric("📈 Total P&L", f"${total_pnl:,.2f}", delta=f"{total_pnl:+.2f}")
col3.metric("📊 Jumlah Posisi", len(df))
col4.metric("🔄 Win Rate", f"{(len(df[df['P&L']>0]) / len(df) * 100):.1f}%" if len(df)>0 else "0%")

# =========================================================
# TABEL PORTOFOLIO DENGAN WARNA
# =========================================================
st.subheader("📋 Detail Posisi")

# Warna P&L
def color_pnl(val):
    if val > 0:
        return 'color: #00ff88'
    elif val < 0:
        return 'color: #ff3b5c'
    return ''

styled_df = df.style.applymap(color_pnl, subset=['P&L', 'P&L %'])
st.dataframe(styled_df, use_container_width=True)

# =========================================================
# VALIDASI SINYAL PER POSISI
# =========================================================
st.subheader("🔄 Validasi Sinyal Real-time")

for _, row in df.iterrows():
    with st.container():
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            st.markdown(f"**{row['Symbol']}**")
            st.caption(f"Entry: ${row['Entry']:.2f} | Now: ${row['Current']:.2f}")
        with col2:
            # Status sinyal
            signal = row['Signal']
            if signal == "BUY":
                st.markdown(f"<span class='signal-buy'>🟢 {signal}</span>", unsafe_allow_html=True)
            elif signal == "SELL":
                st.markdown(f"<span class='signal-sell'>🔴 {signal}</span>", unsafe_allow_html=True)
            else:
                st.markdown(f"<span class='signal-wait'>🟡 {signal}</span>", unsafe_allow_html=True)
            st.caption(f"RSI: {row['RSI']:.1f}")
        with col3:
            # Volume
            st.metric("Volume", f"{row['Volume']:,.0f}", delta=f"{((row['Volume']/row['Volume Avg 5m'])-1)*100:.1f}%")
            if row['Volume'] > row['Volume Avg 5m'] * 1.5:
                st.caption("🔊 Volume spike!")
        
        # Expand untuk detail indikator
        with st.expander(f"📊 Detail Analisis {row['Symbol']}"):
            st.write(f"**EMA20:** {row['EMA20']:.2f} | **EMA50:** {row['EMA50']:.2f}")
            st.write(f"**Reason:** {row['Reason']}")
            # SL/TP
            st.write(f"**Stop Loss:** ${row['SL']:.2f} | **Take Profit:** ${row['TP']:.2f}")
            # Jarak ke SL/TP
            sl_dist = ((row['Current'] - row['SL']) / row['Current']) * 100
            tp_dist = ((row['TP'] - row['Current']) / row['Current']) * 100
            st.progress(min(100, max(0, (row['Current'] - row['SL']) / (row['TP'] - row['SL']) * 100)))
            st.caption(f"Jarak ke SL: {sl_dist:.1f}% | Jarak ke TP: {tp_dist:.1f}%")

# =========================================================
# VISUALISASI POSISI (Chart)
# =========================================================
st.subheader("📈 Visualisasi Posisi")

# Pilih simbol untuk chart
selected_chart = st.selectbox("Pilih simbol untuk chart", df['Symbol'].tolist())

if selected_chart:
    # Ambil data 2 hari terakhir (15m)
    try:
        df_chart = yf.download(f"{selected_chart}-USD", period="2d", interval="15m", progress=False)
        if not df_chart.empty:
            fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05, 
                               row_heights=[0.7, 0.3])
            # Candlestick
            fig.add_trace(go.Candlestick(
                x=df_chart.index,
                open=df_chart['Open'],
                high=df_chart['High'],
                low=df_chart['Low'],
                close=df_chart['Close'],
                name='Price'
            ), row=1, col=1)
            # Volume
            fig.add_trace(go.Bar(
                x=df_chart.index,
                y=df_chart['Volume'],
                name='Volume',
                marker_color='rgba(0,255,136,0.3)'
            ), row=2, col=1)
            
            # Entry line
            row_data = df[df['Symbol'] == selected_chart].iloc[0]
            fig.add_hline(y=row_data['Entry'], line_dash="dash", line_color="#00ff88", 
                         annotation_text="Entry", row=1, col=1)
            fig.add_hline(y=row_data['SL'], line_dash="dash", line_color="#ff3b5c", 
                         annotation_text="SL", row=1, col=1)
            fig.add_hline(y=row_data['TP'], line_dash="dash", line_color="#ffaa00", 
                         annotation_text="TP", row=1, col=1)
            
            fig.update_layout(template="plotly_dark", height=500)
            st.plotly_chart(fig, use_container_width=True)
    except:
        st.warning("Gagal ambil data chart")

# =========================================================
# FOOTER
# =========================================================
st.divider()
st.caption("📊 Portfolio Tracker | Update real-time setiap 10 detik | Data dari Yahoo Finance")

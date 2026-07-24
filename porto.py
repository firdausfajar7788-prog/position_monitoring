import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import yfinance as yf
import requests
from datetime import datetime, timedelta
from streamlit_autorefresh import st_autorefresh
import json
import os

# =========================================================
# PAGE CONFIG
# =========================================================
st.set_page_config(
    page_title="📊 Position Monitoring Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =========================================================
# CUSTOM CSS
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
        transition: all 0.3s ease;
    }
    [data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 30px rgba(0,255,255,0.1);
    }
    [data-testid="stMetricLabel"] { color: #94a3b8; font-size: 13px; }
    [data-testid="stMetricValue"] { color: #f1f5f9; font-size: 24px; font-weight: 700; }
    .profit { color: #00ff88; font-weight: 700; }
    .loss { color: #ff3b5c; font-weight: 700; }
    .neutral { color: #ffaa00; font-weight: 700; }
    .signal-buy { background: #00ff88; color: #000; font-weight: 700; padding: 2px 12px; border-radius: 6px; }
    .signal-sell { background: #ff3b5c; color: #fff; font-weight: 700; padding: 2px 12px; border-radius: 6px; }
    .signal-hold { background: #ffaa00; color: #000; font-weight: 700; padding: 2px 12px; border-radius: 6px; }
    .stButton > button {
        background: linear-gradient(145deg, #00ff88, #00cc66);
        color: #000;
        font-weight: 700;
        border: none;
        border-radius: 10px;
        padding: 10px 24px;
        transition: all 0.3s ease;
    }
    .stButton > button:hover {
        transform: scale(1.03);
        box-shadow: 0 0 30px rgba(0,255,136,0.3);
    }
    .position-card {
        background: linear-gradient(145deg, #111827, #0b1220);
        border: 1px solid #1e293b;
        border-radius: 16px;
        padding: 16px;
        margin: 8px 0;
        transition: all 0.3s ease;
    }
    .position-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 30px rgba(0,255,255,0.1);
    }
</style>
""", unsafe_allow_html=True)

# =========================================================
# SESSION STATE
# =========================================================
if "positions" not in st.session_state:
    st.session_state.positions = []
if "signal_history" not in st.session_state:
    st.session_state.signal_history = []
if "last_update" not in st.session_state:
    st.session_state.last_update = datetime.now()

# =========================================================
# FUNGSI SIMPAN & LOAD POSISI (JSON)
# =========================================================
POSITION_FILE = "positions.json"

def load_positions():
    """Load positions dari file JSON"""
    try:
        if os.path.exists(POSITION_FILE):
            with open(POSITION_FILE, 'r') as f:
                return json.load(f)
    except:
        pass
    return []

def save_positions(positions):
    """Save positions ke file JSON"""
    try:
        with open(POSITION_FILE, 'w') as f:
            json.dump(positions, f, indent=2, default=str)
        return True
    except:
        return False

# Load positions dari file
if not st.session_state.positions:
    st.session_state.positions = load_positions()

# =========================================================
# FUNGSI AMBIL HARGA REAL-TIME
# =========================================================
@st.cache_data(ttl=30)
def get_current_price(symbol):
    """Ambil harga terakhir dari Yahoo Finance"""
    try:
        ticker = yf.Ticker(f"{symbol}-USD")
        data = ticker.history(period="1d", interval="1m")
        if not data.empty:
            return data["Close"].iloc[-1]
        return None
    except:
        return None

@st.cache_data(ttl=60)
def get_detailed_data(symbol):
    """Ambil data detail untuk analisis (RSI, EMA, MACD)"""
    try:
        ticker = yf.Ticker(f"{symbol}-USD")
        df = ticker.history(period="5d", interval="15m")
        if df.empty:
            return None
        
        # Hitung indikator
        df["RSI"] = calculate_rsi(df)
        df["EMA20"] = df["Close"].ewm(span=20, adjust=False).mean()
        df["EMA50"] = df["Close"].ewm(span=50, adjust=False).mean()
        
        # MACD
        ema12 = df["Close"].ewm(span=12, adjust=False).mean()
        ema26 = df["Close"].ewm(span=26, adjust=False).mean()
        df["MACD"] = ema12 - ema26
        df["MACD_Signal"] = df["MACD"].ewm(span=9, adjust=False).mean()
        df["MACD_Hist"] = df["MACD"] - df["MACD_Signal"]
        
        # Support/Resistance sederhana
        recent_high = df["High"].tail(20).max()
        recent_low = df["Low"].tail(20).min()
        
        return {
            "df": df.tail(50),
            "current_price": df["Close"].iloc[-1],
            "rsi": df["RSI"].iloc[-1] if not df["RSI"].isna().iloc[-1] else 50,
            "ema20": df["EMA20"].iloc[-1] if not df["EMA20"].isna().iloc[-1] else df["Close"].iloc[-1],
            "ema50": df["EMA50"].iloc[-1] if not df["EMA50"].isna().iloc[-1] else df["Close"].iloc[-1],
            "macd_hist": df["MACD_Hist"].iloc[-1] if not df["MACD_Hist"].isna().iloc[-1] else 0,
            "support": recent_low,
            "resistance": recent_high,
            "volume": df["Volume"].iloc[-1] if not df.empty else 0,
            "volume_ma": df["Volume"].tail(5).mean() if not df.empty else 0,
        }
    except:
        return None

def calculate_rsi(df, period=14):
    """Hitung RSI"""
    delta = df["Close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

# =========================================================
# FUNGSI ANALISIS SINYAL
# =========================================================
def analyze_signal(symbol, entry_price):
    """Analisis apakah sinyal entry masih valid"""
    data = get_detailed_data(symbol)
    if not data:
        return {
            "signal": "⚠️ NO DATA",
            "score": 0,
            "reasons": ["Tidak ada data"],
            "status": "neutral"
        }
    
    current = data["current_price"]
    rsi = data["rsi"]
    ema20 = data["ema20"]
    ema50 = data["ema50"]
    macd_hist = data["macd_hist"]
    support = data["support"]
    resistance = data["resistance"]
    
    score = 0
    reasons = []
    
    # 1. Posisi harga vs entry
    pnl_pct = ((current - entry_price) / entry_price) * 100
    if pnl_pct > 10:
        score += 10
        reasons.append("✅ Profit > 10%")
    elif pnl_pct > 0:
        score += 5
        reasons.append("✅ In Profit")
    elif pnl_pct > -5:
        score -= 5
        reasons.append("⚠️ Small Loss")
    else:
        score -= 10
        reasons.append("🔴 Loss > 5%")
    
    # 2. RSI
    if rsi < 30:
        score += 15
        reasons.append("🟢 RSI Oversold")
    elif rsi > 70:
        score -= 15
        reasons.append("🔴 RSI Overbought")
    else:
        reasons.append(f"RSI {rsi:.1f}")
    
    # 3. Trend (EMA)
    if current > ema20 > ema50:
        score += 15
        reasons.append("🟢 Uptrend")
    elif current < ema20 < ema50:
        score -= 15
        reasons.append("🔴 Downtrend")
    else:
        reasons.append("🟡 Sideways")
    
    # 4. MACD
    if macd_hist > 0:
        score += 10
        reasons.append("🟢 MACD Bullish")
    else:
        score -= 10
        reasons.append("🔴 MACD Bearish")
    
    # 5. Support/Resistance
    if current < support * 1.02:
        score += 10
        reasons.append("🟢 Near Support")
    elif current > resistance * 0.98:
        score -= 10
        reasons.append("🔴 Near Resistance")
    
    # Signal akhir
    if score >= 30:
        signal = "🟢 STRONG BUY"
        status = "buy"
    elif score >= 15:
        signal = "🟢 BUY"
        status = "buy"
    elif score <= -30:
        signal = "🔴 STRONG SELL"
        status = "sell"
    elif score <= -15:
        signal = "🔴 SELL"
        status = "sell"
    else:
        signal = "🟡 HOLD"
        status = "hold"
    
    return {
        "signal": signal,
        "score": score,
        "reasons": reasons[:4],
        "status": status,
        "current_price": current,
        "rsi": rsi,
        "macd_hist": macd_hist,
        "support": support,
        "resistance": resistance
    }

# =========================================================
# CREATE POSITION CHART
# =========================================================
def create_position_chart(symbol, data, entry_price):
    """Buat chart untuk posisi"""
    if not data or data["df"] is None:
        return None
    
    df = data["df"]
    current = data["current_price"]
    
    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.5, 0.25, 0.25],
        subplot_titles=("Price", "RSI", "MACD")
    )
    
    # Row 1: Candlestick + Entry Line
    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df["Open"],
            high=df["High"],
            low=df["Low"],
            close=df["Close"],
            increasing_line_color="#00ff88",
            decreasing_line_color="#ff3b5c",
            name="Price"
        ),
        row=1, col=1
    )
    
    # EMA
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df["EMA20"],
            line=dict(color="#00a2ff", width=1.5),
            name="EMA20"
        ),
        row=1, col=1
    )
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df["EMA50"],
            line=dict(color="#ffaa00", width=1.5, dash="dash"),
            name="EMA50"
        ),
        row=1, col=1
    )
    
    # Entry Line
    fig.add_hline(
        y=entry_price,
        line_dash="solid",
        line_color="#ff00ff",
        annotation_text=f"ENTRY: ${entry_price:.2f}",
        row=1, col=1
    )
    
    # Support/Resistance
    fig.add_hline(
        y=data["support"],
        line_dash="dot",
        line_color="#00ff88",
        annotation_text="Support",
        row=1, col=1
    )
    fig.add_hline(
        y=data["resistance"],
        line_dash="dot",
        line_color="#ff3b5c",
        annotation_text="Resistance",
        row=1, col=1
    )
    
    # Row 2: RSI
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df["RSI"],
            line=dict(color="#a855f7", width=2),
            name="RSI"
        ),
        row=2, col=1
    )
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)
    
    # Row 3: MACD
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df["MACD"],
            line=dict(color="#00a2ff", width=1.5),
            name="MACD"
        ),
        row=3, col=1
    )
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df["MACD_Signal"],
            line=dict(color="#ff00ff", width=1.5),
            name="Signal"
        ),
        row=3, col=1
    )
    colors = ["#00ff88" if h >= 0 else "#ff3b5c" for h in df["MACD_Hist"]]
    fig.add_trace(
        go.Bar(
            x=df.index,
            y=df["MACD_Hist"],
            marker_color=colors,
            opacity=0.4,
            name="Histogram"
        ),
        row=3, col=1
    )
    
    fig.update_layout(
        template="plotly_dark",
        height=700,
        title=f"{symbol} - Position Monitor",
        hovermode="x unified",
        paper_bgcolor="#0a0a1a",
        plot_bgcolor="#0a0a1a",
        font=dict(color="#94a3b8"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=10, r=10, t=50, b=10)
    )
    
    fig.update_xaxes(gridcolor="rgba(255,255,255,0.03)")
    fig.update_yaxes(gridcolor="rgba(255,255,255,0.03)")
    
    return fig

# =========================================================
# SIDEBAR
# =========================================================
with st.sidebar:
    st.title("⚙️ Position Management")
    
    st.subheader("➕ Add Position")
    col1, col2 = st.columns(2)
    with col1:
        new_symbol = st.text_input("Symbol", value="BTC", placeholder="BTC")
    with col2:
        new_entry = st.number_input("Entry Price", min_value=0.0, value=45000.0, step=100.0, format="%.2f")
    
    new_qty = st.number_input("Quantity", min_value=0.001, value=0.01, step=0.001, format="%.3f")
    new_date = st.date_input("Entry Date", value=datetime.now())
    
    if st.button("➕ Add Position", use_container_width=True):
        if new_symbol and new_entry > 0 and new_qty > 0:
            position = {
                "symbol": new_symbol.upper(),
                "entry_price": new_entry,
                "quantity": new_qty,
                "entry_date": new_date.strftime("%Y-%m-%d"),
                "created_at": datetime.now().isoformat()
            }
            st.session_state.positions.append(position)
            save_positions(st.session_state.positions)
            st.success(f"✅ {new_symbol.upper()} added!")
            st.rerun()
        else:
            st.error("❌ Please fill all fields")
    
    st.divider()
    
    # Refresh Settings
    st.subheader("🔄 Settings")
    refresh_interval = st.slider("Refresh (detik)", 5, 60, 15)
    
    if st.button("🔄 Refresh All", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    
    st.divider()
    
    # Total Summary
    st.subheader("📊 Total Portfolio")
    total_value = 0
    total_pnl = 0
    total_invested = 0
    
    for pos in st.session_state.positions:
        price = get_current_price(pos["symbol"])
        if price:
            current_value = price * pos["quantity"]
            invested = pos["entry_price"] * pos["quantity"]
            total_value += current_value
            total_invested += invested
            total_pnl += (current_value - invested)
    
    st.metric("💰 Total Value", f"${total_value:,.2f}")
    st.metric("📈 Total P&L", f"${total_pnl:,.2f}", 
              delta=f"{total_pnl:+.2f}", delta_color="normal")
    st.metric("📊 Positions", len(st.session_state.positions))

# =========================================================
# MAIN DASHBOARD
# =========================================================
st.title("📊 Position Monitoring Dashboard")
st.caption(f"🕐 Last Update: {st.session_state.last_update.strftime('%Y-%m-%d %H:%M:%S')}")

# Update waktu
st.session_state.last_update = datetime.now()

# =========================================================
# POSITION CARDS
# =========================================================
if not st.session_state.positions:
    st.info("📭 No positions yet. Add your first position in the sidebar!")
else:
    # Summary Metrics Row
    total_value = 0
    total_pnl = 0
    winning_positions = 0
    
    for pos in st.session_state.positions:
        price = get_current_price(pos["symbol"])
        if price:
            current_value = price * pos["quantity"]
            invested = pos["entry_price"] * pos["quantity"]
            pnl = current_value - invested
            total_value += current_value
            total_pnl += pnl
            if pnl > 0:
                winning_positions += 1
    
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("💰 Total Value", f"${total_value:,.2f}")
    c2.metric("📈 Total P&L", f"${total_pnl:,.2f}", 
              delta=f"{total_pnl:+.2f}", delta_color="normal")
    c3.metric("🎯 Win Rate", f"{winning_positions / max(1, len(st.session_state.positions)) * 100:.0f}%")
    c4.metric("📊 Positions", len(st.session_state.positions))
    
    st.divider()
    
    # =========================================================
    # POSITION CARDS
    # =========================================================
    for idx, pos in enumerate(st.session_state.positions):
        symbol = pos["symbol"]
        entry_price = pos["entry_price"]
        quantity = pos["quantity"]
        entry_date = pos.get("entry_date", "N/A")
        
        # Ambil harga terkini
        current_price = get_current_price(symbol)
        data = get_detailed_data(symbol)
        
        with st.container():
            col1, col2, col3 = st.columns([1, 1, 1.5])
            
            with col1:
                st.markdown(f"### {symbol}")
                st.caption(f"Entry: {entry_date}")
                
                if current_price:
                    pnl = (current_price - entry_price) * quantity
                    pnl_pct = ((current_price - entry_price) / entry_price) * 100
                    
                    # P&L Display
                    if pnl > 0:
                        st.markdown(f'<span class="profit">💰 ${pnl:,.2f} ({pnl_pct:+.2f}%)</span>', unsafe_allow_html=True)
                    elif pnl < 0:
                        st.markdown(f'<span class="loss">📉 ${pnl:,.2f} ({pnl_pct:+.2f}%)</span>', unsafe_allow_html=True)
                    else:
                        st.markdown(f'<span class="neutral">➖ ${pnl:,.2f} (0.00%)</span>', unsafe_allow_html=True)
                    
                    st.caption(f"Entry: ${entry_price:,.2f} | Current: ${current_price:,.2f}")
                    st.caption(f"Qty: {quantity:.4f} | Value: ${current_price * quantity:,.2f}")
                else:
                    st.warning("⚠️ No price data")
            
            with col2:
                if data:
                    # Signal Analysis
                    analysis = analyze_signal(symbol, entry_price)
                    
                    st.metric("Signal", analysis["signal"])
                    st.metric("Score", f"{analysis['score']}/100")
                    
                    # RSI & MACD
                    col_rsi, col_macd = st.columns(2)
                    with col_rsi:
                        st.metric("RSI", f"{analysis['rsi']:.1f}")
                    with col_macd:
                        st.metric("MACD", "🟢" if analysis['macd_hist'] > 0 else "🔴")
                    
                    # Reasons
                    with st.expander("📊 Analysis Details"):
                        for reason in analysis["reasons"]:
                            st.write(f"• {reason}")
                else:
                    st.info("⏳ Loading analysis...")
            
            with col3:
                # Actions
                st.markdown("#### Actions")
                if st.button(f"📈 View Chart", key=f"chart_{idx}"):
                    st.session_state[f"show_chart_{idx}"] = not st.session_state.get(f"show_chart_{idx}", False)
                
                if st.button(f"❌ Close Position", key=f"close_{idx}"):
                    # Log close
                    if current_price:
                        pnl = (current_price - entry_price) * quantity
                        st.session_state.signal_history.append({
                            "symbol": symbol,
                            "entry_price": entry_price,
                            "exit_price": current_price,
                            "quantity": quantity,
                            "pnl": pnl,
                            "exit_date": datetime.now().isoformat()
                        })
                    del st.session_state.positions[idx]
                    save_positions(st.session_state.positions)
                    st.rerun()
                
                # Show Chart jika tombol diklik
                if st.session_state.get(f"show_chart_{idx}", False) and data:
                    fig = create_position_chart(symbol, data, entry_price)
                    if fig:
                        st.plotly_chart(fig, use_container_width=True)
            
            st.divider()

# =========================================================
# TRADE HISTORY
# =========================================================
if st.session_state.signal_history:
    st.subheader("📜 Trade History")
    df_history = pd.DataFrame(st.session_state.signal_history)
    st.dataframe(df_history, use_container_width=True, hide_index=True)

# =========================================================
# AUTO REFRESH
# =========================================================
st_autorefresh(interval=refresh_interval * 1000, key="refresh_portfolio")

# =========================================================
# FOOTER
# =========================================================
st.divider()
st.caption(
    f"🔄 Refresh setiap {refresh_interval} detik | "
    f"Total Positions: {len(st.session_state.positions)} | "
    f"Data from Yahoo Finance"
)

import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import feedparser
from datetime import datetime

# Configurazione pagina
st.set_page_config(
    page_title="Financial Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personalizzato
st.markdown("""
    <style>
        .main { background-color: #0e1117; }
        .metric-card {
            background-color: #1e2130;
            border-radius: 10px;
            padding: 15px;
            text-align: center;
        }
        footer-text {
            text-align: center;
            color: #888;
            font-size: 13px;
        }
    </style>
""", unsafe_allow_html=True)

st.title("📈 Financial Dashboard — Indici, Stock & Sentiment")
st.markdown("Analisi correlazioni tra mercati globali e news geopolitiche/macro")
st.divider()

# --- SIDEBAR ---
st.sidebar.header("⚙️ Impostazioni")

modalita = st.sidebar.radio("Modalità:", ["📊 Indici Globali", "🏢 Singole Stock"])

periodo = st.sidebar.selectbox(
    "Periodo di analisi:",
    options=["1 mese", "3 mesi", "6 mesi", "1 anno"],
    index=1
)
periodo_map = {"1 mese": "1mo", "3 mesi": "3mo", "6 mesi": "6mo", "1 anno": "1y"}

# --- DATI ---
@st.cache_data(ttl=3600)
def scarica_dati(ticker, periodo):
    dati = yf.download(ticker, period=periodo, progress=False, auto_adjust=True)
    return dati

@st.cache_data(ttl=300)
def scarica_info(ticker):
    try:
        t = yf.Ticker(ticker)
        return t.info
    except:
        return {}

# --- INDICI ---
indici_disponibili = {
    "S&P 500 (USA)": "^GSPC",
    "NASDAQ (USA)": "^IXIC",
    "DAX (Germania)": "^GDAXI",
    "FTSE 100 (UK)": "^FTSE",
    "Nikkei 225 (Giappone)": "^N225",
    "CAC 40 (Francia)": "^FCHI",
    "IBEX 35 (Spagna)": "^IBEX",
    "Hang Seng (Hong Kong)": "^HSI",
}

# --- STOCK ---
stock_disponibili = {
    "Apple": "AAPL",
    "Microsoft": "MSFT",
    "NVIDIA": "NVDA",
    "Tesla": "TSLA",
    "Amazon": "AMZN",
    "Google": "GOOGL",
    "Meta": "META",
    "LVMH": "MC.PA",
    "Ferrari": "RACE",
    "Stellantis": "STLA",
    "ENI": "ENI.MI",
    "Enel": "ENEI.MI",
}

if modalita == "📊 Indici Globali":
    selezionati = st.sidebar.multiselect(
        "Seleziona indici:",
        options=list(indici_disponibili.keys()),
        default=["S&P 500 (USA)", "DAX (Germania)", "Nikkei 225 (Giappone)"]
    )
    mappa = indici_disponibili
else:
    selezionati = st.sidebar.multiselect(
        "Seleziona stock:",
        options=list(stock_disponibili.keys()),
        default=["Apple", "NVIDIA", "Tesla"]
    )
    mappa = stock_disponibili

# --- METRICHE LIVE ---
if selezionati:
    st.subheader("📌 Performance oggi")
    cols = st.columns(len(selezionati))
    
    for i, nome in enumerate(selezionati):
        ticker = mappa[nome]
        dati = scarica_dati(ticker, "5d")
        if not dati.empty:
            close = dati["Close"].squeeze()
            ultimo = float(close.iloc[-1])
            precedente = float(close.iloc[-2])
            variazione = ((ultimo - precedente) / precedente) * 100
            colore = "🟢" if variazione >= 0 else "🔴"
            cols[i].metric(
                label=nome,
                value=f"{ultimo:,.2f}",
                delta=f"{variazione:+.2f}%"
            )

    st.divider()

    # --- CANDLESTICK ---
    st.subheader("🕯️ Grafico Candlestick")
    
    ticker_scelto = st.selectbox("Scegli su cui vedere il candlestick:", selezionati)
    ticker = mappa[ticker_scelto]
    dati = scarica_dati(ticker, periodo_map[periodo])

    if not dati.empty:
        fig = go.Figure(data=[go.Candlestick(
            x=dati.index,
            open=dati["Open"].squeeze(),
            high=dati["High"].squeeze(),
            low=dati["Low"].squeeze(),
            close=dati["Close"].squeeze(),
            name=ticker_scelto,
            increasing_line_color="#00c853",
            decreasing_line_color="#ff1744"
        )])
        fig.update_layout(
            title=f"Candlestick — {ticker_scelto}",
            xaxis_title="Data",
            yaxis_title="Prezzo",
            xaxis_rangeslider_visible=False,
            height=500,
            template="plotly_dark",
            plot_bgcolor="#1e2130",
            paper_bgcolor="#1e2130",
        )
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # --- HEATMAP CORRELAZIONI ---
    if len(selezionati) >= 2:
        st.subheader("🔥 Heatmap Correlazioni")
        
        prezzi = pd.DataFrame()
        for nome in selezionati:
            ticker = mappa[nome]
            dati = scarica_dati(ticker, periodo_map[periodo])
            if not dati.empty:
                prezzi[nome] = dati["Close"].squeeze()

        correlazioni = prezzi.pct_change().corr()

        fig_corr = go.Figure(data=go.Heatmap(
            z=correlazioni.values,
            x=correlazioni.columns.tolist(),
            y=correlazioni.index.tolist(),
            colorscale="RdYlGn",
            zmin=-1, zmax=1,
            text=correlazioni.round(2).values,
            texttemplate="%{text}",
        ))
        fig_corr.update_layout(
            title="Correlazione rendimenti giornalieri",
            height=400,
            template="plotly_dark",
            paper_bgcolor="#1e2130",
        )
        st.plotly_chart(fig_corr, use_container_width=True)
        st.caption("💡 1.0 = si muovono insieme | 0 = nessuna relazione | -1.0 = direzioni opposte")
        st.divider()

# --- FEAR & GREED INDEX ---
st.subheader("😱 Fear & Greed Index (VIX come proxy)")
st.caption("Il VIX misura la volatilità attesa — valori alti = paura, valori bassi = euforia")

@st.cache_data(ttl=3600)
def scarica_vix():
    return yf.download("^VIX", period="3mo", progress=False, auto_adjust=True)

vix = scarica_vix()
if not vix.empty:
    vix_attuale = float(vix["Close"].squeeze().iloc[-1])
    
    if vix_attuale < 15:
        sentiment = "😄 Euforia — mercati molto tranquilli"
        colore = "🟢"
    elif vix_attuale < 20:
        sentiment = "😊 Ottimismo — volatilità bassa"
        colore = "🟡"
    elif vix_attuale < 30:
        sentiment = "😟 Nervosismo — attenzione"
        colore = "🟠"
    else:
        sentiment = "😱 Paura — alta volatilità"
        colore = "🔴"

    col1, col2 = st.columns(2)
    col1.metric("VIX attuale", f"{vix_attuale:.2f}", help="Indice di volatilità S&P500")
    col2.markdown(f"### {colore} {sentiment}")

    fig_vix = go.Figure()
    fig_vix.add_trace(go.Scatter(
        x=vix.index,
        y=vix["Close"].squeeze(),
        fill="tozeroy",
        line=dict(color="#ff6d00"),
        name="VIX"
    ))
    fig_vix.add_hline(y=20, line_dash="dash", line_color="yellow", annotation_text="Soglia nervosismo (20)")
    fig_vix.add_hline(y=30, line_dash="dash", line_color="red", annotation_text="Soglia paura (30)")
    fig_vix.update_layout(
        title="VIX — Ultimi 3 mesi",
        height=300,
        template="plotly_dark",
        paper_bgcolor="#1e2130",
        plot_bgcolor="#1e2130",
    )
    st.plotly_chart(fig_vix, use_container_width=True)

st.divider()

# --- NEWS ---
st.subheader("🌍 News Geopolitiche & Macro")

@st.cache_data(ttl=1800)
def scarica_news():
    feed_urls = [
        "https://feeds.bbci.co.uk/news/business/rss.xml",
        "https://feeds.reuters.com/reuters/businessNews",
    ]
    notizie = []
    for url in feed_urls:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:6]:
                notizie.append({
                    "titolo": entry.get("title", "N/A"),
                    "fonte": feed.feed.get("title", url),
                    "link": entry.get("link", "#"),
                    "data": entry.get("published", "N/A")
                })
        except:
            pass
    return notizie

notizie = scarica_news()
if notizie:
    for n in notizie:
        st.markdown(f"**[{n['titolo']}]({n['link']})** — *{n['fonte']}* — {n['data']}")
        st.divider()
else:
    st.warning("News non disponibili al momento.")

# --- FOOTER ---
st.markdown("""
---
<p style='text-align: center; color: #888; font-size: 13px;'>
    📈 Financial Dashboard — Sviluppata da <strong>Marco Pantaleoni</strong><br>
    Dati: Yahoo Finance & RSS pubblici | Solo a scopo educativo
</p>
""", unsafe_allow_html=True)
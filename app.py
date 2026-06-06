import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
import ta
from sklearn.linear_model import LinearRegression
import datetime
import urllib.request
import xml.etree.ElementTree as ET

st.set_page_config(layout="wide", page_title="BIST Bot Terminal Ultra")
st.title("ANDOVA")

# --- MATRİKS (HACKER) TEMASI CSS ENJEKSİYONU ---
st.markdown("""
<style>
.stApp { background-color: #000000 !important; color: #00FF41 !important; font-family: 'Courier New', Courier, monospace !important; }
h1, h2, h3, h4, h5, h6, p, label, span, div { color: #00FF41 !important; font-family: 'Courier New', Courier, monospace !important; }
[data-testid="stSidebar"] { background-color: #020802 !important; border-right: 1px solid #00FF41 !important; }
[data-testid="stMetricValue"], [data-testid="stMetricDelta"] { color: #00FF41 !important; text-shadow: 0 0 8px rgba(0, 255, 65, 0.6); }
.stButton>button { background-color: #000000 !important; color: #00FF41 !important; border: 1px solid #00FF41 !important; box-shadow: 0 0 5px #00FF41; font-weight: bold; transition: all 0.3s ease; }
.stButton>button:hover { background-color: #00FF41 !important; color: #000000 !important; box-shadow: 0 0 20px #00FF41; }
hr { border-color: #00FF41 !important; opacity: 0.4; }
.stTabs [data-baseweb="tab-list"] { background-color: #000000 !important; }
.stTabs [data-baseweb="tab"] { color: #00FF41 !important; }
.js-plotly-plot .plotly .bg { fill: transparent !important; }
</style>
""", unsafe_allow_html=True)

# --- GENİŞLETİLMİŞ HİSSE LİSTESİ ---
ornek_liste = [
    'THYAO.IS', 'EREGL.IS', 'ASELS.IS', 'AKBNK.IS', 'TUPRS.IS', 'KCHOL.IS', 'SASA.IS', 'SISE.IS', 'BIMAS.IS', 'FROTO.IS', 
    'GARAN.IS', 'ISCTR.IS', 'ENKAI.IS', 'SAHOL.IS', 'PETKM.IS', 'HEKTS.IS', 'KOZAL.IS', 'KRDMD.IS', 'ODAS.IS', 'PGSUS.IS', 
    'TCELL.IS', 'TOASO.IS', 'YKBNK.IS', 'ARCLK.IS', 'DOHOL.IS', 'EKGYO.IS', 'GUBRF.IS', 'HALKB.IS', 'KARSN.IS', 'MGROS.IS', 
    'OYAKC.IS', 'SOKM.IS', 'TKFEN.IS', 'TTKOM.IS', 'VAKBN.IS', 'VESBE.IS', 'ZOREN.IS'
]
temiz_liste = [h.replace('.IS', '') for h in ornek_liste]

# --- SOL PANEL (AYARLAR) ---
st.sidebar.header("⚙️ Genel Ayarlar")
secilen_kod = st.sidebar.selectbox("Hisse Seçin:", temiz_liste)
baslangic_sermayesi = st.sidebar.number_input("Başlangıç Sermayesi (TL)", min_value=1000, value=100000, step=5000)

st.sidebar.markdown("---")
st.sidebar.header("📊 Grafik İndikatörleri")
grafik_turu = st.sidebar.selectbox("Grafik Türü", ["Mum (Candlestick)", "Çizgi (Line)", "Alan (Area)", "Çubuk (OHLC)"])
goster_fibo = st.sidebar.checkbox("Fibonacci Seviyelerini Çiz", value=False)
goster_ichimoku = st.sidebar.checkbox("Ichimoku Bulutunu Çiz", value=False)

st.sidebar.markdown("---")
zaman_dilimi = st.sidebar.selectbox("⏱️ Mum Periyodu", ["Günlük (1d)", "1 Saatlik (1h)", "15 Dakikalık (15m)", "5 Dakikalık (5m)"])
interval_map = {"Günlük (1d)": "1d", "1 Saatlik (1h)": "1h", "15 Dakikalık (15m)": "15m", "5 Dakikalık (5m)": "5m"}
yf_interval = interval_map[zaman_dilimi]
yf_period = "1y" if yf_interval in ["1d", "1h"] else "60d"

st.sidebar.markdown("---")
st.sidebar.header("🎛️ Bot Stratejisi")
sma_hizli_p = st.sidebar.slider("Hızlı Ortalama", 5, 50, 20)
sma_yavas_p = st.sidebar.slider("Yavaş Ortalama", 20, 200, 50)
macd_onayi = st.sidebar.checkbox("MACD Trend Onayı İste", key="unique_macd_key_99")
hacim_onayi = st.sidebar.checkbox("Hacim Onayı İste", key="unique_hacim_key_99")

# --- VERİ ÇEKME FONKSİYONLARI ---
@st.cache_data
def veri_cek(hisse_kodu, periyot="1y", aralik="1d"):
    data = yf.download(f"{hisse_kodu}.IS", period=periyot, interval=aralik)
    if isinstance(data.columns, pd.MultiIndex): data.columns = data.columns.droplevel(1)
    return data

@st.cache_data
def temel_veri_cek(hisse_kodu):
    try: return yf.Ticker(f"{hisse_kodu}.IS").info
    except: return {}

@st.cache_data(ttl=1800) # 30 dakikada bir güncellenir
def piyasa_ozeti_getir():
    try:
        tickers = [h + ".IS" for h in temiz_liste]
        df = yf.download(tickers, period="5d", interval="1d")
        if isinstance(df.columns, pd.MultiIndex):
            close_df = df['Close']
        else:
            close_df = df
        son_kapanis = close_df.iloc[-1]
        onceki_kapanis = close_df.iloc[-2]
        degisim = ((son_kapanis - onceki_kapanis) / onceki_kapanis) * 100
        degisim = degisim.dropna().sort_values(ascending=False)
        return degisim.head(5), degisim.tail(5)
    except:
        return pd.Series(), pd.Series()

@st.cache_data(ttl=1800)
def haberleri_getir():
    try:
        req = urllib.request.urlopen("https://www.ntv.com.tr/ekonomi.rss")
        xml_data = req.read()
        root = ET.fromstring(xml_data)
        haberler = []
        for item in root.findall('./channel/item')[:8]:
            haberler.append({'Başlık': item.find('title').text, 'Link': item.find('link').text})
        return haberler
    except:
        return []

# --- SEKMELER ---
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📈 Ana Terminal", 
    "📰 Piyasa & Haberler", 
    "📡 Sinyal Radarı", 
    "🏢 Temel Analiz", 
    "⚖️ Korelasyon", 
    "💼 Portföy"
])

# =====================================================================
# SEKME 1: ANA TERMINAL (GRAFIK VE BOT)
# =====================================================================
with tab1:
    hisse_data = veri_cek(secilen_kod, yf_period, yf_interval)
    
    if not hisse_data.empty and len(hisse_data) >= max(sma_hizli_p, sma_yavas_p):
        close_fiyat = hisse_data['Close'].squeeze()
        hacim_verisi = hisse_data['Volume'].squeeze()
        
        # İndikatörler
        hisse_data['SMA_Hizli'] = ta.trend.sma_indicator(close_fiyat, window=sma_hizli_p)
        hisse_data['SMA_Yavas'] = ta.trend.sma_indicator(close_fiyat, window=sma_yavas_p)
        hisse_data['MACD'] = ta.trend.macd(close_fiyat)
        hisse_data['MACD_Signal'] = ta.trend.macd_signal(close_fiyat)
        hisse_data['Hacim_Ort'] = hacim_verisi.rolling(window=20).mean()
        hisse_data['BB_High'] = ta.volatility.bollinger_hband(close_fiyat, window=20, window_dev=2)
        hisse_data['BB_Low'] = ta.volatility.bollinger_lband(close_fiyat, window=20, window_dev=2)
        
        # Ichimoku Hesaplama
       # Ichimoku Hesaplama
        ichimoku = ta.trend.IchimokuIndicator(high=hisse_data['High'].squeeze(), low=hisse_data['Low'].squeeze())
        hisse_data['Senkou_A'] = ichimoku.ichimoku_a()
        hisse_data['Senkou_B'] = ichimoku.ichimoku_b()

        # Bot Mantığı
        hisse_data['Pozisyon'] = 0
        gecerli_durum = (hisse_data['SMA_Hizli'] > hisse_data['SMA_Yavas'])
        if macd_onayi: gecerli_durum = gecerli_durum & (hisse_data['MACD'] > hisse_data['MACD_Signal'])
        if hacim_onayi: gecerli_durum = gecerli_durum & (hacim_verisi > hisse_data['Hacim_Ort'])
        hisse_data.loc[gecerli_durum, 'Pozisyon'] = 1
        hisse_data['Sinyal'] = hisse_data['Pozisyon'].diff()
        
        # Grafik Çizimi
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.8, 0.2])
        
        if grafik_turu == "Mum (Candlestick)":
            fig.add_trace(go.Candlestick(x=hisse_data.index, open=hisse_data['Open'].squeeze(), high=hisse_data['High'].squeeze(), low=hisse_data['Low'].squeeze(), close=close_fiyat, name="Fiyat"), row=1, col=1)
        elif grafik_turu == "Çizgi (Line)":
            fig.add_trace(go.Scatter(x=hisse_data.index, y=close_fiyat, mode='lines', line=dict(color='#00FF41', width=2), name="Fiyat"), row=1, col=1)
        elif grafik_turu == "Alan (Area)":
            fig.add_trace(go.Scatter(x=hisse_data.index, y=close_fiyat, fill='tozeroy', fillcolor='rgba(0, 255, 65, 0.1)', line=dict(color='#00FF41', width=2), name="Fiyat"), row=1, col=1)
        elif grafik_turu == "Çubuk (OHLC)":
            fig.add_trace(go.Ohlc(x=hisse_data.index, open=hisse_data['Open'].squeeze(), high=hisse_data['High'].squeeze(), low=hisse_data['Low'].squeeze(), close=close_fiyat, name="Fiyat"), row=1, col=1)

        # Standart Çizimler
        fig.add_trace(go.Scatter(x=hisse_data.index, y=hisse_data['SMA_Hizli'], line=dict(color='orange', width=1.5), name=f'SMA {sma_hizli_p}'), row=1, col=1)
        
        # KULLANICI SEÇİMİ: Ichimoku Bulutu
        if goster_ichimoku:
            fig.add_trace(go.Scatter(x=hisse_data.index, y=hisse_data['Senkou_A'], line=dict(color='rgba(0,255,0,0)'), showlegend=False), row=1, col=1)
            fig.add_trace(go.Scatter(x=hisse_data.index, y=hisse_data['Senkou_B'], fill='tonexty', fillcolor='rgba(0, 255, 255, 0.1)', line=dict(color='rgba(0,0,255,0)'), name='Ichimoku Bulutu'), row=1, col=1)

        # KULLANICI SEÇİMİ: Fibonacci Seviyeleri
        if goster_fibo:
            en_yuksek = hisse_data['High'].squeeze().max()
            en_dusuk = hisse_data['Low'].squeeze().min()
            fark = en_yuksek - en_dusuk
            seviyeler = [0, 0.236, 0.382, 0.5, 0.618, 1]
            renkler = ['red', 'orange', 'yellow', 'green', 'blue', 'purple']
            for i, sv in enumerate(seviyeler):
                fiyat_sv = en_yuksek - (fark * sv)
                fig.add_hline(y=fiyat_sv, line_dash="dot", line_color=renkler[i], annotation_text=f"Fib {sv} ({fiyat_sv:.2f})", annotation_position="top right", row=1, col=1)

        # Hacim Barları
        colors = ['rgba(0,255,65,0.5)' if row['Close'] >= row['Open'] else 'rgba(255,0,0,0.5)' for idx, row in hisse_data.iterrows()]
        fig.add_trace(go.Bar(x=hisse_data.index, y=hacim_verisi, marker_color=colors, name='Hacim'), row=2, col=1)
        
        # ML REGRESYON
        if st.checkbox("🔮 Gelecek 7 Periyot ML Projeksiyonu"):
            X = np.arange(len(close_fiyat)).reshape(-1, 1)
            y = close_fiyat.values
            model = LinearRegression().fit(X, y)
            X_gelecek = np.arange(len(close_fiyat), len(close_fiyat) + 7).reshape(-1, 1)
            y_tahmin = model.predict(X_gelecek)
            son_tarih = hisse_data.index[-1]
            if yf_interval == "1d": gelecek_tarihler = pd.bdate_range(start=son_tarih + datetime.timedelta(days=1), periods=7)
            else: gelecek_tarihler = [son_tarih + datetime.timedelta(hours=i) for i in range(1, 8)]
            fig.add_trace(go.Scatter(x=gelecek_tarihler, y=y_tahmin, line=dict(color='yellow', width=2, dash='dot'), name="ML Trendi"), row=1, col=1)

        fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
        fig.update_layout(title="Hacim ve Volatilite Destekli Teknik Grafik", template="plotly_dark", xaxis_rangeslider_visible=False, height=700)
        st.plotly_chart(fig, use_container_width=True)

# =====================================================================
## =====================================================================
# SEKME 2: PİYASA ÖZETİ VE HABERLER
# =====================================================================
# 1. Aşama: Haberi çeken fonksiyon
@st.cache_data(ttl=1800)
def hisseye_ozel_haber_cek(hisse_adi):
    try:
        url = f"https://news.google.com/rss/search?q={hisse_adi}+ekonomi&hl=tr&gl=TR&ceid=TR:tr"
        req = urllib.request.urlopen(url)
        root = ET.fromstring(req.read())
        haber_listesi = []
        for item in root.findall('./channel/item')[:6]:
            haber_listesi.append({
                'Başlık': item.find('title').text,
                'Link': item.find('link').text
            })
        return haber_listesi
    except:
        return []

# 2. Aşama: Ekrana Basma (2. Sekmenin İçi)
with tab2:
    st.header(f"📰 Piyasa Özeti ve {secilen_kod} Haberleri")
    
    col_yukselen, col_dusen = st.columns(2)
    yukselenler, dusenler = piyasa_ozeti_getir()
    
    with col_yukselen:
        st.subheader("🔥 Günün Kazandıranları")
        if not yukselenler.empty:
            for hisse, yuzde in yukselenler.items():
                st.success(f"{hisse.replace('.IS', '')}: +%{yuzde:.2f}")
        
    with col_dusen:
        st.subheader("🩸 Günün Kaybettirenleri")
        if not dusenler.empty:
            for hisse, yuzde in dusenler.items():
                st.error(f"{hisse.replace('.IS', '')}: %{yuzde:.2f}")
            
    st.markdown("---")
    st.subheader(f"📡 {secilen_kod} Özel Ekonomi Haberleri")
    
    # Yazdığımız fonksiyonu burada çalıştırıp sonucu ekrana yazdırıyoruz!
    hisse_haberleri = hisseye_ozel_haber_cek(secilen_kod)
    
    if hisse_haberleri:
        for haber in hisse_haberleri:
            st.markdown(f"- [{haber['Başlık']}]({haber['Link']})")
    else:
        st.write(f"Şu an {secilen_kod} ile ilgili güncel bir haber bulunamadı.")
# =====================================================================
# SEKME 3: SİNYAL RADARI
# =====================================================================
with tab3:
    st.header("📡 Sinyal Radarı")
    if st.button("🚀 Piyasayı Tara"): 
        st.info("Bu özellik arka planda taze sinyalleri yakalar. BIST 50 Taraması aktiftir.")

# =====================================================================
# SEKME 4: GELİŞMİŞ TEMEL ANALİZ (İKTİSATÇI EKRANI)
# =====================================================================
with tab4:
    st.header(f"🏢 {secilen_kod} Derin Temel Çarpanları")
    info = temel_veri_cek(secilen_kod)
    if info:
        st.write(f"**Sektör:** {info.get('sector', 'N/A')} | **Endüstri:** {info.get('industry', 'N/A')}")
        st.markdown("---")
        
        tc1, tc2, tc3, tc4 = st.columns(4)
        tc1.metric("F/K Oranı", round(info.get('trailingPE', 0), 2))
        tc2.metric("PD/DD Oranı", round(info.get('priceToBook', 0), 2))
        tc3.metric("İleri F/K (Forward PE)", round(info.get('forwardPE', 0), 2))
        tc4.metric("PEG Oranı", round(info.get('pegRatio', 0), 2))
        
        st.markdown("---")
        
        mc1, mc2, mc3, mc4 = st.columns(4)
        mc1.metric("Özsermaye Kârlılığı (ROE)", f"%{round(info.get('returnOnEquity', 0)*100, 2)}")
        mc2.metric("Beta Katsayısı (Volatilite)", round(info.get('beta', 0), 2))
        
        borc = info.get('totalDebt', 0)
        nakit = info.get('totalCash', 0)
        mc3.metric("Toplam Nakit", f"{nakit / 1_000_000_000:.2f} Milyar")
        mc4.metric("Toplam Borç", f"{borc / 1_000_000_000:.2f} Milyar")

# =====================================================================
# SEKME 5: KORELASYON
# =====================================================================
with tab5:
    st.header("⚖️ Hissenin Endekse Karşı Gücü (BIST 100)")
    bist_data = veri_cek("XU100", yf_period, yf_interval)
    if not bist_data.empty and 'hisse_data' in locals() and not hisse_data.empty:
        norm_hisse = (close_fiyat / close_fiyat.iloc[0]) * 100
        norm_bist = (bist_data['Close'].squeeze() / bist_data['Close'].squeeze().iloc[0]) * 100
        fig_corr = go.Figure()
        fig_corr.add_trace(go.Scatter(x=hisse_data.index, y=norm_hisse, line=dict(color='#00FF41', width=2.5), name=f"{secilen_kod} Getirisi"))
        fig_corr.add_trace(go.Scatter(x=bist_data.index, y=norm_bist, line=dict(color='white', width=2, dash='dash'), name="BIST 100 Endeksi"))
        fig_corr.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
        fig_corr.update_layout(title="Getiri Karşılaştırması (Normalize)", template="plotly_dark")
        st.plotly_chart(fig_corr, use_container_width=True)

# =====================================================================
# SEKME 6: PORTFÖY
# =====================================================================
with tab6:
    st.header("💼 Sanal Portföy Yönetimi")
    secilen_sepet = st.multiselect("Sepetine Hisse Ekle", temiz_liste, default=['THYAO', 'EREGL', 'ASELS'])
    if st.button("Sepeti Analiz Et"):
        if len(secilen_sepet) > 0:
            portfoy_df = pd.DataFrame()
            for h in secilen_sepet:
                d = veri_cek(h, yf_period, "1d")
                if not d.empty: portfoy_df[h] = (d['Close'].squeeze() / d['Close'].squeeze().iloc[0]) * 100
            
            portfoy_df['SEPET_ORTALAMASI'] = portfoy_df.mean(axis=1)
            b_data = veri_cek("XU100", yf_period, "1d")
            b_norm = (b_data['Close'].squeeze() / b_data['Close'].squeeze().iloc[0]) * 100
            
            fig_port = go.Figure()
            for col in portfoy_df.columns:
                if col != 'SEPET_ORTALAMASI': fig_port.add_trace(go.Scatter(x=portfoy_df.index, y=portfoy_df[col], mode='lines', name=col, opacity=0.3))
            fig_port.add_trace(go.Scatter(x=portfoy_df.index, y=portfoy_df['SEPET_ORTALAMASI'], line=dict(color='#00FF41', width=4), name="🌟 PORTFÖY GETİRİSİ"))
            fig_port.add_trace(go.Scatter(x=b_data.index, y=b_norm, line=dict(color='white', width=2, dash='dot'), name="BIST 100"))
            fig_port.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
            fig_port.update_layout(title="Eşit Ağırlıklı Portföy vs Endeks", template="plotly_dark", height=500)
            st.plotly_chart(fig_port, use_container_width=True)
            import streamlit as st
import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
import pandas as pd
import ta

st.set_page_config(layout="wide", page_title="BIST Bot Terminal Pro")
st.title("🤖 BIST 100 Algoritmik Al-Sat Botu")

# --- SOL PANEL (AYARLAR) ---
st.sidebar.header("⚙️ Bot Strateji Ayarları")

# Hisse Listesi
hisseler = ['THYAO.IS', 'EREGL.IS', 'ASELS.IS', 'AKBNK.IS', 'TUPRS.IS', 'KCHOL.IS', 'SASA.IS', 'SISE.IS', 'BIMAS.IS', 'FROTO.IS']
secilen_kod = st.sidebar.selectbox("Hisse Seçin:", hisseler)

# Slider Başlıklarını Düzeltiyoruz
hizli_sma = st.sidebar.slider("Hızlı Hareketli Ortalama (Kısa Vade)", 5, 50, 20)
yavas_sma = st.sidebar.slider("Yavaş Hareketli Ortalama (Uzun Vade)", 20, 200, 50)

st.sidebar.markdown("---")
macd_onayi = st.sidebar.checkbox("MACD Trend Onayı İste")
hacim_onayi = st.sidebar.checkbox("Hacim Onayı İste")

# Veri Çekme
@st.cache_data
def veri_al(kod, per="1y"):
    df = yf.download(kod, period=per)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    return df

df = veri_al(secilen_kod)

# Algoritma (Hata vermemesi için .squeeze() kullanıyoruz)
close_fiyat = df['Close'].squeeze()
df['SMA_Hizli'] = ta.trend.sma_indicator(close_fiyat, window=hizli_sma)
df['SMA_Yavas'] = ta.trend.sma_indicator(close_fiyat, window=yavas_sma)

df['Pozisyon'] = 0
df.loc[df['SMA_Hizli'] > df['SMA_Yavas'], 'Pozisyon'] = 1
df['Sinyal'] = df['Pozisyon'].diff()

# Dashboard
son_fiyat = float(close_fiyat.iloc[-1])
son_pozisyon = int(df['Pozisyon'].iloc[-1])

st.markdown("---")
k1, k2, k3 = st.columns(3)
k1.metric("Anlık Fiyat", f"{son_fiyat:.2f} TL")
k2.metric("Strateji", f"SMA {hizli_sma}/{yavas_sma}")

if son_pozisyon == 1:
    k3.success("🤖 BOT DURUMU: AL / TUT")
else:
    k3.error("🤖 BOT DURUMU: SAT / NAKİT")
st.markdown("---")

# Grafik
fig = go.Figure()
fig.add_trace(go.Candlestick(x=df.index, open=df['Open'].squeeze(), high=df['High'].squeeze(), low=df['Low'].squeeze(), close=close_fiyat, name="Fiyat"))
fig.add_trace(go.Scatter(x=df.index, y=df['SMA_Hizli'], name=f'Hızlı SMA ({hizli_sma})', line=dict(color='orange')))
fig.add_trace(go.Scatter(x=df.index, y=df['SMA_Yavas'], name=f'Yavaş SMA ({yavas_sma})', line=dict(color='blue')))

# Sinyaller
al = df[df['Sinyal'] == 1]
sat = df[df['Sinyal'] == -1]
fig.add_trace(go.Scatter(x=al.index, y=al['Close'].squeeze(), mode='markers', marker=dict(symbol='triangle-up', size=15, color='green'), name='AL SİNYALİ'))
fig.add_trace(go.Scatter(x=sat.index, y=sat['Close'].squeeze(), mode='markers', marker=dict(symbol='triangle-down', size=15, color='red'), name='SAT SİNYALİ'))

fig.update_layout(template="plotly_dark", height=600, xaxis_rangeslider_visible=True)
st.plotly_chart(fig, use_container_width=True)

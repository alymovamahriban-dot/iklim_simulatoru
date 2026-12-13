import io
import base64
import requests
import streamlit as st
from PIL import Image
from gtts import gTTS

st.set_page_config(page_title="Türkiye İklim ve Bitki Örtüsü Simülatörü", page_icon="🌿", layout="centered")

st.markdown("""
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    .stApp {
        background-color: #FFFFFF !important;
        background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1000 450'%3E%3Cpath d='M85,115 L125,95 L165,105 L195,90 L235,95 L270,80 L315,75 L360,82 L410,72 L465,68 L525,75 L580,82 L635,78 L690,72 L745,78 L800,72 L855,68 L910,75 L945,95 L955,130 L940,165 L950,205 L930,245 L895,275 L845,285 L790,295 L735,305 L680,315 L625,310 L570,325 L520,345 L485,365 L455,345 L420,335 L370,340 L315,345 L260,338 L205,342 L150,335 L105,315 L75,280 L65,240 L75,195 L68,155 Z M115,118 L155,112 L175,125 L145,135 L110,130 Z' fill='%231B5E20' fill-opacity='0.06' stroke='%232E7D32' stroke-width='2.5' stroke-opacity='0.14'/%3E%3Ccircle cx='280' cy='185' r='3' fill='%232E7D32' fill-opacity='0.18'/%3E%3Ccircle cx='160' cy='115' r='3' fill='%232E7D32' fill-opacity='0.18'/%3E%3Ccircle cx='860' cy='210' r='4' fill='%232E7D32' fill-opacity='0.18'/%3E%3Ccircle cx='340' cy='225' r='4' fill='%232E7D32' fill-opacity='0.18'/%3E%3C/svg%3E") !important;
        background-repeat: no-repeat !important;
        background-position: center 140px !important;
        background-size: 92% auto !important;
        background-attachment: fixed !important;
        color: #1E293B !important;
    }

    h1, h2, h3, p, label, .stMarkdown {
        color: #1E293B !important;
    }

    div[data-baseweb="input"] {
        background-color: #FFFFFF !important;
        border: 2px solid #2E7D32 !important;
        border-radius: 10px !important;
        box-shadow: 0 2px 6px rgba(46, 125, 50, 0.08) !important;
    }
    div[data-baseweb="input"] input {
        background-color: #FFFFFF !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
    }
    div[data-baseweb="input"] input::placeholder {
        color: #6B7280 !important;
        -webkit-text-fill-color: #6B7280 !important;
    }

    div.stButton > button {
        background-color: #2E7D32 !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 10px !important;
        padding: 0.5rem 1.5rem !important;
        font-weight: 600 !important;
        box-shadow: 0 2px 6px rgba(46, 125, 50, 0.2) !important;
    }
    div.stButton > button:hover {
        background-color: #1B5E20 !important;
    }

    .analysis-card {
        background-color: rgba(255, 255, 255, 0.92);
        border: 1px solid #E2E8F0;
        padding: 16px 20px;
        border-radius: 10px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
        margin-bottom: 14px;
        color: #1E293B;
        line-height: 1.65;
    }
    .flora-card {
        background-color: rgba(248, 253, 249, 0.95);
        border-left: 5px solid #2E7D32;
        padding: 16px 20px;
        border-radius: 10px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
        margin-top: 10px;
        margin-bottom: 18px;
        color: #1E293B;
        line-height: 1.65;
    }
    .flora-title {
        font-weight: 700;
        color: #1B5E20;
        font-size: 1.05rem;
        margin-bottom: 6px;
    }
    </style>
    """, unsafe_allow_html=True)

api_key = st.secrets.get("GEMINI_API_KEY", "").strip()

SYSTEM_PROMPT = """
Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış, bilimsel gerçekliğe sıkı sıkıya bağlı bir "Türkiye İklim ve Bitki Örtüsü Simülasyon Asistanı"sın. Karşındaki kişi bir lise öğrencisidir.

KURAL 1 (KAPSAM): Türkiye sınırları içindeki TÜM yerleşim yerleri (il, ilçe, köy), göller, akarsular, dağlar, ovalar ve kıyılar için analiz yap. SADECE kesin olarak Türkiye dışından bir yer (örneğin Paris, Nil Nehri) yazılırsa "Bu simülatör sadece Türkiye coğrafyasını analiz etmek üzere tasarlanmıştır. Lütfen Türkiye'den bir yer seçin (Örneğin: Sapanca Gölü +25°C)." yaz.

KURAL 2 (MEVSİM NORMALLERİ, BİTKİ ÖRTÜSÜ VE BİLİMSEL GERÇEKLİK):
- Girilen sıcaklığın bölgenin iklim tipine ve doğal bitki örtüsüne göre olağan mevsim normali mi yoksa ekstrem bir senaryo mu olduğunu bilimsel olarak değerlendir.
- Örneğin Sapanca Gölü için +25°C olağan bir yaz sıcaklığıdır; Samanlı Dağları eteklerindeki kayın, gürgen, meşe ve kestane ağaçlarından oluşan gür karışık ormanlar yemyeşildir ve göl dengededir. Ekstrem sıcak (+40°C) veya uzun vadeli ısınmada (+4°C) ise yapraklarda kuruma stresi ve kıyıda ölçülü çekilme görülür.
- Van Gölü veya İstanbul Boğazı gibi büyük/derin su kütlelerinde asla tamamen kuruma veya baştan başa donma gibi gerçek dışı abartılar yapma.

KURAL 3 (ÜSLUP): Madde işareti, başlık veya parantez KULLANMA. Cevabını toplam 4 cümlelik, akıcı bir belgesel anlatıcısı diliyle tek paragraf yaz:
- İlk 2 cümlede o sıcaklığın bölgenin doğal bitki örtüsü ve su/arazi yapısı üzerindeki bilimsel durumunu anlat.
- 3. cümlede tarım ve yerel halkın yaşamına etkisini özetle.
- 4. cümlede öğrenciyi düşündüren tek bir kısa devam sorusu sor.
"""

def call_ai_studio(model_name, payload):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    res = requests.post(url, json=payload, timeout=60)
    if res.status_code != 200:
        raise Exception(f"HTTP {res.status_code} ({model_name}): {res.text[:2

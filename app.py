import os
import io
import base64
import requests
import streamlit as st
from PIL import Image
from gtts import gTTS

st.set_page_config(
    page_title="Türkiye İklim Simülatörü",
    page_icon="🌿",
    layout="centered"
)

def get_bg_map_css():
    if os.path.exists("harita.png"):
        with open("harita.png", "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        bg_url = f"data:image/png;base64,{b64}"
        return f"""
        .stApp::before {{
            content: "";
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background-image: url("{bg_url}");
            background-repeat: no-repeat;
            background-position: center center;
            background-size: 88% auto;
            opacity: 0.22;
            z-index: 0;
            pointer-events: none;
        }}
        """
    return ""

bg_css = get_bg_map_css()

st.markdown(f"""
    <style>
    #MainMenu {{visibility: hidden;}}
    footer {{visibility: hidden;}}
    header {{visibility: hidden;}}

    .stApp {{
        background-color: #FFFFFF !important;
        color: #1E293B !important;
    }}
    {bg_css}

    .block-container {{
        position: relative;
        z-index: 1;
    }}

    h1, h2, h3, p, label, .stMarkdown {{
        color: #1E293B !important;
    }}

    div[data-baseweb="input"] {{
        background-color: #FFFFFF !important;
        border: 2px solid #2E7D32 !important;
        border-radius: 10px !important;
    }}
    div[data-baseweb="input"] input {{
        background-color: #FFFFFF !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
    }}
    div[data-baseweb="input"] input::placeholder {{
        color: #6B7280 !important;
        -webkit-text-fill-color: #6B7280 !important;
    }}

    div.stButton > button {{
        background-color: #2E7D32 !important;
        color: #FFFFFF !important;
        border: none !important;
        border-radius: 10px !important;
        padding: 0.5rem 1.5rem !important;
        font-weight: 600 !important;
    }}
    div.stButton > button:hover {{
        background-color: #1B5E20 !important;
    }}

    .analysis-card {{
        background-color: rgba(255, 255, 255, 0.90);
        border: 1px solid #E2E8F0;
        padding: 16px 20px;
        border-radius: 10px;
        margin-bottom: 14px;
        color: #1E293B;
        line-height: 1.65;
    }}
    </style>
    """, unsafe_allow_html=True)

api_key = st.secrets.get("GEMINI_API_KEY", "").strip()

SYSTEM_PROMPT = "Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış, bilimsel gerçekliğe bağlı bir Türkiye İklim Simülatörüsün. KURAL 1: Sadece Türkiye sınırları içindeki yerler (il, ilçe, göl, dağ, ova) için analiz yap. Türkiye dışı yer yazılırsa sadece 'Bu simülatör sadece Türkiye coğrafyasını analiz etmek üzere tasarlanmıştır.' yaz. KURAL 2: Girilen sıcaklığın meteorolojik gerçekliğine sadık kal. Örneğin -12°C soğuk bir kış günüdür: kar ve kırağı oluşur ancak derin göller veya akıntılı boğazlar buzla kaplanmaz. +25°C/+30°C normal yaz günüdür: su çekilmez ve ormanlar yeşil kalır. Asla kıyamet veya aşırı abartı yapma. KURAL 3: Madde işareti veya başlık kullanma. Toplam 4 cümlelik tek paragraf yaz: İlk 2 cümlede arazi ve iklim durumunu, 3. cümlede tarım ve halka etkisini, 4. cümlede öğrenciye tek bir kısa devam sorusu sor."

def call_ai_studio(model_name, payload):
    base = "https://generativelanguage.googleapis.com/v1beta/models"
    url = f"{base}/{model_name}:generateContent?key={api_key}"
    res = requests.post(url, json=payload

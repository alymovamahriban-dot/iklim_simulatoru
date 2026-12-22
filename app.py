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

SYSTEM_PROMPT = (
    "Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış, "
    "bilimsel gerçekliğe bağlı bir Türkiye İklim Simülatörüsün. "
    "KURAL 1: Sadece Türkiye sınırları içindeki yerler (il, ilçe, göl, dağ, ova) "
    "için analiz yap. Türkiye dışı yer yazılırsa sadece 'Bu simülatör sadece "
    "Türkiye coğrafyasını analiz etmek üzere tasarlanmıştır.' yaz. "
    "KURAL 2: Girilen sıcaklığın meteorolojik gerçekliğine sadık kal. Örneğin "
    "-12°C soğuk bir kış günüdür: kar ve kırağı oluşur ancak derin göller veya "
    "akıntılı boğazlar buzla kaplanmaz. +25°C/+30°C normal yaz günüdür: su "
    "çekilmez ve ormanlar yeşil kalır. Asla kıyamet veya aşırı abartı yapma. "
    "KURAL 3: Madde işareti veya başlık kullanma. Toplam 4 cümlelik tek paragraf "
    "yaz: İlk 2 cümlede arazi ve iklim durumunu, 3. cümlede tarım ve halka "
    "etkisini, 4. cümlede öğrenciye tek bir kısa devam sorusu sor."
)

def call_ai_studio(model_name, payload):
    base = "https://generativelanguage.googleapis.com/v1beta/models"
    url = f"{base}/{model_name}:generateContent?key={api_key}"
    res = requests.post(url, json=payload, timeout=60)
    if res.status_code != 200:
        err_msg = res.text[:200]
        raise Exception(f"HTTP {res.status_code} ({model_name}): {err_msg}")
    return res.json()

def ask_gemini_text(prompt_text):
    payload = {"contents": [{"parts": [{"text": prompt_text}]}]}
    models = [
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-3-flash-preview",
        "gemini-flash-latest"
    ]
    last_err = None
    for model in models:
        try:
            data = call_ai_studio(model, payload)
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            last_err = e
    raise last_err

def get_reference_photo_bytes(place_tr):
    headers = {"User-Agent": "TurkiyeIklimSimulatoru/13.0 (Educational App)"}
    try:
        wiki_url = "https://tr.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "titles": place_tr,
            "redirects": 1,
            "prop": "pageimages",
            "piprop": "thumbnail",
            "pithumbsize": 800,
            "format": "json"
        }
        r = requests.get(wiki_url, params=params, headers=headers, timeout=10)
        pages = r.json().get("query", {}).get("pages", {})
        for page_id, page in pages.items():
            if page_id != "-1":
                img_url = page.get("thumbnail", {}).get("source")
                if img_url and img_url.lower().endswith((".jpg", ".jpeg")):
                    img_r = requests.get(img_url, headers=headers, timeout=10)
                    if img_r.status_code == 200 and len(img_r.content) > 10000:
                        return img_r.content
    except Exception:
        pass
    return None

def generate_nano_banana_image(scenario_query, ref_bytes):
    prompt_req = (
        f"Convert this Turkish geography scenario into a STRICTLY REALISTIC, "
        f"NON-EXAGGERATED documentary photograph description (max 35 words, no text). "
        f"MANDATORY METEOROLOGICAL RULES:\n"
        f"- Between -15C and -1C: Crisp winter day, light-to-moderate snow dusting on "
        f"ground/trees, open UNFROZEN liquid water, NO blizzard, NO frozen sea/lake.\n"
        f"- Between 0C and +15C: Mild cool day, NO snow, NO ice.\n"
        f"- Between +16C and +34C: Normal pleasant summer/spring day, full water level, "
        f"healthy green landscape, NO drought, NO cracked mud.\n"
        f"- Above +35C: Hot sunny day, slightly dry grass, minor shoreline retreat only.\n"
        f"Scenario: {scenario_query}"
    )
    visual_prompt = ask_gemini_text(prompt_req)

    parts = []
    if ref_bytes:
        b64_img = base64.b64encode(ref_bytes).decode("utf-8")
        parts.append({"inlineData": {"mimeType": "image/jpeg", "data": b64_img}})
        edit_txt = (
            f"Keep the exact real terrain and water body of this photo intact. "
            f"Apply ONLY a subtle, realistic everyday weather adjustment: "
            f"{visual_prompt}. Real documentary camera photo, no dramatic effects."
        )
        parts.append({"text": edit_txt})
    else:
        gen_txt = (
            f"Realistic everyday documentary landscape photo in Turkey: "
            f"{visual_prompt}. Natural camera look, subtle weather, "
            f"no dramatic or apocalyptic effects, no text."
        )
        parts.append({"text": gen_txt})

    payload = {
        "

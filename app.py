import os
import io
import base64
import requests
import streamlit as st
from PIL import Image
from gtts import gTTS

st.set_page_config(
    page_title="Türkiye İklim ve Bitki Örtüsü Simülatörü",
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
    .flora-card {{
        background-color: rgba(248, 253, 249, 0.92);
        border-left: 5px solid #2E7D32;
        padding: 16px 20px;
        border-radius: 10px;
        margin-top: 10px;
        margin-bottom: 18px;
        color: #1E293B;
        line-height: 1.65;
    }}
    .flora-title {{
        font-weight: 700;
        color: #1B5E20;
        font-size: 1.05rem;
        margin-bottom: 6px;
    }}
    </style>
    """, unsafe_allow_html=True)

api_key = st.secrets.get("GEMINI_API_KEY", "").strip()

SYSTEM_PROMPT = (
    "Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış, "
    "bilimsel gerçekliğe bağlı bir Türkiye İklim ve Bitki Örtüsü Simülatörüsün. "
    "KURAL 1: Sadece Türkiye sınırları içindeki yerler (il, ilçe, göl, dağ, ova) "
    "için analiz yap. Türkiye dışı yer yazılırsa sadece 'Bu simülatör sadece "
    "Türkiye coğrafyasını analiz etmek üzere tasarlanmıştır.' yaz. "
    "KURAL 2: Girilen sıcaklığın meteorolojik gerçekliğine sadık kal. Örneğin "
    "-12°C soğuk bir kış günüdür: kar ve kırağı oluşur ancak derin göller veya "
    "akıntılı boğazlar buzla kaplanmaz. +25°C/+30°C normal yaz günüdür: su "
    "çekilmez ve ormanlar yeşil kalır. Asla kıyamet veya aşırı abartı yapma. "
    "KURAL 3: Madde işareti veya başlık kullanma. Toplam 4 cümlelik tek paragraf "
    "yaz: İlk 2 cümlede bitki örtüsü ve arazi durumunu, 3. cümlede tarım ve "
    "halka etkisini, 4. cümlede öğrenciye tek bir kısa devam sorusu sor."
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
    headers = {"User-Agent": "TurkiyeIklimSimulatoru/12.0 (Educational App)"}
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

def generate_nano_banana_image(scenario_query, flora_detail, ref_bytes):
    prompt_req = (
        f"Convert this Turkish geography scenario into a STRICTLY REALISTIC, "
        f"NON-EXAGGERATED documentary photograph description (max 35 words, no text). "
        f"MANDATORY METEOROLOGICAL RULES:\n"
        f"- Between -15C and -1C: Crisp winter day, light-to-moderate snow dusting on "
        f"ground/trees, open UNFROZEN liquid water, NO blizzard, NO frozen sea/lake.\n"
        f"- Between 0C and +15C: Mild cool day, NO snow, NO ice.\n"
        f"- Between +16C and +34C: Normal pleasant summer/spring day, full water level, "
        f"healthy green vegetation, NO drought, NO cracked mud.\n"
        f"- Above +35C: Hot sunny day, slightly dry grass, minor shoreline retreat only.\n"
        f"Local flora to show: {flora_detail}\n"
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
            f"Realistic everyday documentary landscape photo in Turkey showing "
            f"authentic local vegetation: {visual_prompt}. Natural camera look, "
            f"subtle weather, no dramatic or apocalyptic effects, no text."
        )
        parts.append({"text": gen_txt})

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"]}
    }

    img_models = [
        "gemini-2.5-flash-image",
        "gemini-3-pro-image-preview",
        "gemini-3.5-flash-image"
    ]
    for img_model in img_models:
        try:
            data = call_ai_studio(img_model, payload)
            for candidate in data.get("candidates", []):
                for part in candidate.get("content", {}).get("parts", []):
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and "data" in inline:
                        return base64.b64decode(inline["data"])
        except Exception:
            pass
    return None

@st.cache_data(ttl=3600, show_spinner=False)
def generate_simulation_v12(clean_query):
    analysis_text = ask_gemini_text(f"{SYSTEM_PROMPT}\n\nSenaryo: {clean_query}")
    flora_detail = ""
    image_data = None

    if "sadece Türkiye coğrafyasını" not in analysis_text:
        flora_req = (
            f"Lise Coğrafya öğrencisi için bu Türkiye bölgesinin doğal bitki "
            f"örtüsünü 3-4 cümleyle anlat (başlık veya madde işareti yok): "
            f"1) Hakim bitki formasyonu (orman, maki, bozkır vb.), "
            f"2) Karakteristik ağaç/bitki türleri, "
            f"3) Bu sıcaklıkta bitkilerin durumu. Sorgu: {clean_query}"
        )
        flora_detail = ask_gemini_text(flora_req)

        place_req = (
            f"Bu metindeki Türkiye yer adını Türkçe Wikipedia başlığı olarak "
            f"SADECE yer adı şeklinde yaz (Örn: Sapanca Gölü, Tuz Gölü, "
            f"Van Gölü, Antalya): {clean_query}"
        )
        place_tr = ask_gemini_text(place_req)
        ref_bytes = get_reference_photo_bytes(place_tr)
        image_data = generate_nano_banana_image(
            clean_query, flora_detail, ref_bytes
        )

    tts = gTTS(text=analysis_text, lang="tr")
    audio_bytes = io.BytesIO()
    tts.write_to_fp(audio_bytes)
    return analysis_text, flora_detail, audio_bytes.getvalue(), image_data

st.title("🌿 Türkiye İklim ve Bitki Örtüsü Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın")

user_input = st.text_input(
    "Senaryo Girişi:",
    placeholder="Örn: Sapanca Gölü -12°C veya Antalya +35°C"
)

if st.button("Simüle Et 🚀", type="primary"):
    if not api_key:
        st.error("GEMINI_API_KEY bulunamadı.")
    elif not user_input.strip():
        st.warning("Lütfen Türkiye'den bir bölge ve sıcaklık girin.")
    else:
        with st.spinner("İklim verileri ve bitki örtüsü hazırlanıyor..."):
            try:
                q = " ".join(user_input.strip().split())
                analysis_text, flora_detail, audio_data, image_data = (
                    generate_simulation_v12(q)
                )

                st.subheader("Coğrafi Analiz")
                st.markdown(
                    f'<div class="analysis-card">{analysis_text}</div>',
                    unsafe_allow_html=True
                )

                if flora_detail:
                    st.markdown(
                        f'<div class="flora-card">'
                        f'<div class="flora-title">🌱 Bölgenin Doğal Bitki Örtüsü (Flora)</div>'
                        f'<div>{flora_detail}</div></div>',
                        unsafe_allow_html=True
                    )

                st.audio(audio_data, format="audio/mp3")

                if image_data:
                    image = Image.open(io.BytesIO(image_data))
                    st.image(
                        image,
                        caption=f"{q} - İklim ve Bitki Örtüsü Görünümü",
                        use_container_width=True
                    )
            except Exception as e:
                st.error(f"Hata Detayı: {e}")


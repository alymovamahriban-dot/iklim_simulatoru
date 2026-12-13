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

TR_MAP_SVG = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' "
    "viewBox='0 0 1000 450'%3E%3Cpath d='M85,115 L125,95 L165,105 "
    "L195,90 L235,95 L270,80 L315,75 L360,82 L410,72 L465,68 L525,75 "
    "L580,82 L635,78 L690,72 L745,78 L800,72 L855,68 L910,75 L945,95 "
    "L955,130 L940,165 L950,205 L930,245 L895,275 L845,285 L790,295 "
    "L735,305 L680,315 L625,310 L570,325 L520,345 L485,365 L455,345 "
    "L420,335 L370,340 L315,345 L260,338 L205,342 L150,335 L105,315 "
    "L75,280 L65,240 L75,195 L68,155 Z M115,118 L155,112 L175,125 "
    "L145,135 L110,130 Z' fill='%231B5E20' fill-opacity='0.06' "
    "stroke='%232E7D32' stroke-width='2.5' stroke-opacity='0.14'/%3E%3C/svg%3E"
)

st.markdown(f"""
    <style>
    #MainMenu {{visibility: hidden;}}
    footer {{visibility: hidden;}}
    header {{visibility: hidden;}}

    .stApp {{
        background-color: #FFFFFF !important;
        background-image: url("{TR_MAP_SVG}") !important;
        background-repeat: no-repeat !important;
        background-position: center 140px !important;
        background-size: 92% auto !important;
        background-attachment: fixed !important;
        color: #1E293B !important;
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
        background-color: rgba(255, 255, 255, 0.92);
        border: 1px solid #E2E8F0;
        padding: 16px 20px;
        border-radius: 10px;
        margin-bottom: 14px;
        color: #1E293B;
        line-height: 1.65;
    }}
    .flora-card {{
        background-color: rgba(248, 253, 249, 0.95);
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
    "KURAL 2: Girilen sıcaklığın mevsim normali mi yoksa ekstrem mi olduğunu "
    "bilimsel değerlendir. Sapanca Gölü için +25°C olağan yaz sıcaklığıdır, "
    "ormanlar yemyeşildir; sadece +38°C üstünde kuruma stresi olur. Van Gölü "
    "veya Boğaz gibi büyük su kütlelerinde asla tamamen kuruma veya donma "
    "gibi abartılar yapma. "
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
    headers = {"User-Agent": "TurkiyeIklimSimulatoru/10.0 (Educational App)"}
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

def generate_nano_banana_image(scenario_query, analysis_text, flora_detail, ref_bytes):
    prompt_req = (
        f"Write a scientifically realistic English visual description (max 35 words, "
        f"no text) of this Turkish location emphasizing its true local flora: "
        f"{flora_detail}. If temperature is normal seasonal weather (like +25C "
        f"for Sapanca), show lush green trees and full water with NO drought or "
        f"cracked mud. Scenario: {scenario_query} | Analysis: {analysis_text}"
    )
    visual_prompt = ask_gemini_text(prompt_req)

    parts = []
    if ref_bytes:
        b64_img = base64.b64encode(ref_bytes).decode("utf-8")
        parts.append({"inlineData": {"mimeType": "image/jpeg", "data": b64_img}})
        edit_txt = (
            f"Keep the exact geography of this Turkish location photo and show "
            f"its authentic local vegetation: {visual_prompt}. Photorealistic, no text."
        )
        parts.append({"text": edit_txt})
    else:
        gen_txt = (
            f"Wide-angle photorealistic nature photo in Turkey showing the landscape "
            f"and authentic local flora: {visual_prompt}. Daylight, no text."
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
def generate_simulation_v10(clean_query):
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
            clean_query, analysis_text, flora_detail, ref_bytes
        )

    tts = gTTS(text=analysis_text, lang="tr")
    audio_bytes = io.BytesIO()
    tts.write_to_fp(audio_bytes)
    return analysis_text, flora_detail, audio_bytes.getvalue(), image_data

st.title("🌿 Türkiye İklim ve Bitki Örtüsü Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın")

user_input = st.text_input(
    "Senaryo Girişi:",
    placeholder="Örn: Sapanca Gölü +25°C veya Antalya +38°C"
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
                    generate_simulation_v10(q)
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

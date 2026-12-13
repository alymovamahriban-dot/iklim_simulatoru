import io
import base64
import requests
import streamlit as st
from PIL import Image
from gtts import gTTS

st.set_page_config(page_title="Türkiye İklim ve Bitki Örtüsü Simülatörü", page_icon="🌿", layout="centered")

# Bembeyaz arka plan üzerinde zarif Türkiye haritası filigranı + beyaz arama kutusu CSS'i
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

    /* Arama kutusu (Text Input) bembeyaz arka plan ve yeşil kenarlık */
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

    /* Simüle Et butonu */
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

    /* Coğrafi Analiz ve Bitki Örtüsü kartları */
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
        raise Exception(f"HTTP {res.status_code} ({model_name}): {res.text[:250]}")
    return res.json()

def ask_gemini_text(prompt_text):
    payload = {"contents": [{"parts": [{"text": prompt_text}]}]}
    last_err = None
    for model in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview", "gemini-flash-latest"]:
        try:
            data = call_ai_studio(model, payload)
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            last_err = e
    raise last_err

def get_reference_photo_bytes(place_tr):
    headers = {"User-Agent": "TurkiyeIklimSimulatoru/9.0 (Educational App)"}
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

    try:
        commons_url = "https://commons.wikimedia.org/w/api.php"
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": f'filetype:bitmap "{place_tr}"',
            "gsrnamespace": 6,
            "gsrlimit": 5,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": 800,
            "format": "json"
        }
        r = requests.get(commons_url, params=params, headers=headers, timeout=10)
        pages = r.json().get("query", {}).get("pages", {})
        for page in pages.values():
            thumb_url = page.get("imageinfo", [{}])[0].get("thumburl")
            if thumb_url and thumb_url.lower().endswith((".jpg", ".jpeg")):
                img_r = requests.get(thumb_url, headers=headers, timeout=10)
                if img_r.status_code == 200 and len(img_r.content) > 15000:
                    return img_r.content
    except Exception:
        pass

    return None

def generate_nano_banana_image(scenario_query, analysis_text, flora_detail, ref_img_bytes=None):
    visual_prompt = ask_gemini_text(
        f"""Write a scientifically accurate, realistic English visual description (max 40 words, no text/labels) of this Turkish location emphasizing BOTH its true natural vegetation/flora and the realistic weather/climate state.
        CRITICAL RULES:
        1. Prominently feature the real local vegetation in the foreground and surrounding slopes based on this flora profile: {flora_detail}
        2. If the temperature is normal seasonal weather (like +25°C for Sapanca), show vibrant, healthy, lush green trees and full water with NO drought, NO mist/fog, and NO cracked mud.
        3. Only show dried grass, leaf stress, or shoreline retreat if the scenario explicitly describes extreme heatwaves (+38°C or higher) or multi-degree warming anomalies.
        Scenario: {scenario_query} | Analysis: {analysis_text}"""
    )

    parts = []
    if ref_img_bytes:
        b64_img = base64.b64encode(ref_img_bytes).decode("utf-8")
        parts.append({
            "inlineData": {
                "mimeType": "image/jpeg",
                "data": b64_img
            }
        })
        parts.append({
            "text": f"Keep the exact real-world geography and terrain of this Turkish location photograph, and clearly showcase its authentic local vegetation and seasonal appearance: {visual_prompt}. Wide-angle photorealistic documentary nature photograph, no exaggeration, no text."
        })
    else:
        parts.append({
            "text": f"Wide-angle photorealistic documentary nature photograph in Turkey clearly showing both the landscape and the authentic local flora in the foreground: {visual_prompt}. Natural daylight, scientifically accurate, no exaggeration, no text."
        })

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"]}
    }

    img_models = [
        "gemini-2.5-flash-image",
        "gemini-3-pro-image-preview",
        "gemini-3.5-flash-image",
        "nano-banana-pro-preview"
    ]
    for img_model in img_models:
        try:
            data = call_ai_studio(img_model, payload)
            for candidate in data.get("candidates", []):
                for part in candidate.get("content", {}).get("parts", []):
                    inline_data = part.get("inlineData") or part.get("inline_data")
                    if inline_data and "data" in inline_data:
                        return base64.b64decode(inline_data["data"])
        except Exception:
            pass
    return None

@st.cache_data(ttl=3600, show_spinner=False)
def generate_simulation_v9(clean_query):
    analysis_text = ask_gemini_text(f"{SYSTEM_PROMPT}\n\nÖğrenci Senaryosu: {clean_query}")

    flora_detail = ""
    image_data = None

    if "sadece Türkiye coğrafyasını" not in analysis_text:
        flora_detail = ask_gemini_text(
            f"""Lise Coğrafya dersi öğrencisi için bu sorgudaki Türkiye'ye ait bölgenin doğal bitki örtüsünü anlatan 3-4 cümlelik akıcı, öğretici bir açıklama yaz (madde işareti veya başlık kullanma).
            Şunları mutlaka belirt:
            1. Bölgenin hakim bitki formasyonu (orman, maki, bozkır, çayır vb.) ve yükseltiye/iklime bağlı dağılışı.
            2. Bölgede yetişen karakteristik ağaç ve bitki türleri (örneğin kayın, gürgen, kızılçam, zeytin, geven, üzerlik vb.).
            3. Girilen sıcaklık senaryosunda bu bitki türlerinin nasıl tepki verdiği (yeşilliğini koruma, yaprak dökme, kuruma stresi veya don dayanımı).
            Sorgu: {clean_query}"""
        )

        place_tr = ask_gemini_text(
            f"Bu metindeki Türkiye'ye ait yer adını Türkçe Wikipedia madde başlığı formatında SADECE yer adı olarak yaz (Örn: Sapanca Gölü, Tuz Gölü, Van Gölü, Ağrı Dağı, Antalya). Başka hiçbir kelime veya noktalama işareti yazma: {clean_query}"
        )
        ref_bytes = get_reference_photo_bytes(place_tr)
        image_data = generate_nano_banana_image(clean_query, analysis_text, flora

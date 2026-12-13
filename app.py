import io
import base64
import requests
import streamlit as st
from PIL import Image
from gtts import gTTS

st.set_page_config(page_title="Türkiye İklim ve Bitki Örtüsü Simülatörü", page_icon="🌿", layout="centered")

# Siyah arka planı tamamen kaldıran, açık/ferah tema ve beyaz arama kutusu CSS'i
st.markdown("""
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    .stApp {
        background-color: #F4F7F5 !important;
        color: #1E293B !important;
    }

    h1, h2, h3, p, label, .stMarkdown {
        color: #1E293B !important;
    }

    /* Arama kutusu (Text Input) beyaz arka plan ve net kenarlık */
    div[data-baseweb="input"] {
        background-color: #FFFFFF !important;
        border: 2px solid #2E7D32 !important;
        border-radius: 10px !important;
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
    }
    div.stButton > button:hover {
        background-color: #1B5E20 !important;
    }

    /* Bitki örtüsü özel bilgi kartı */
    .flora-card {
        background-color: #FFFFFF;
        border-left: 5px solid #2E7D32;
        padding: 16px 20px;
        border-radius: 10px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
        margin-top: 14px;
        margin-bottom: 18px;
        color: #1E293B;
        line-height: 1.6;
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
    headers = {"User-Agent": "TurkiyeIklimSimulatoru/8.0 (Educational App)"}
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
def generate_simulation_v8(clean_query):
    analysis_text = ask_gemini_text(f"{SYSTEM_PROMPT}\n\nÖğrenci Senaryosu: {clean_query}")

    flora_detail = ""
    image_data = None

    if "sadece Türkiye coğrafyasını" not in analysis_text:
        # Bölgenin bitki örtüsü hakkında detaylı ve öğretici paragraf üretir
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
        image_data = generate_nano_banana_image(clean_query, analysis_text, flora_detail, ref_bytes)

    tts = gTTS(text=analysis_text, lang="tr")
    audio_bytes = io.BytesIO()
    tts.write_to_fp(audio_bytes)
    audio_data = audio_bytes.getvalue()

    return analysis_text, flora_detail, audio_data, image_data

st.title("🌿 Türkiye İklim ve Bitki Örtüsü Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın *(Örn: Sapanca Gölü +25°C, Antalya +38°C veya Konya Ovası +3°C)*")

user_input = st.text_input("Senaryo Girişi:", placeholder="Örn: Sapanca Gölü +25°C veya Kaz Dağları -5°C")

if st.button("Simüle Et 🚀", type="primary"):
    if not api_key:
        st.error("GEMINI_API_KEY bulunamadı. Streamlit Settings -> Secrets kısmını kontrol edin.")
    elif not user_input.strip():
        st.warning("Lütfen Türkiye'den bir bölge ve sıcaklık değişimi girin.")
    else:
        with st.spinner("İklim verileri, bölgenin bitki örtüsü ve simülasyon görüntüsü hazırlanıyor..."):
            try:
                normalized_input = " ".join(user_input.strip().split())
                analysis_text, flora_detail, audio_data, image_data = generate_simulation_v8(normalized_input)

                st.subheader("Coğrafi Analiz")
                st.write(analysis_text)

                if flora_detail:
                    st.markdown(f"""
                    <div class="flora-card">
                        <div class="flora-title">🌱 Bölgenin Doğal Bitki Örtüsü (Flora)</div>
                        <div>{flora_detail}</div>
                    </div>
                    """, unsafe_allow_html=True)

                st.audio(audio_data, format="audio/mp3")

                if image_data:
                    image = Image.open(io.BytesIO(image_data))
                    st.image(image, caption=f"{normalized_input} - İklim ve Bitki Örtüsü Görünümü", use_container_width=True)

            except Exception as e:
                st.error(f"Hata Detayı: {e}")

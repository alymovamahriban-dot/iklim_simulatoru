import io
import base64
import requests
import streamlit as st
from PIL import Image
from gtts import gTTS

st.set_page_config(page_title="Türkiye İklim Simülatörü", page_icon="🌍", layout="centered")

st.markdown("""
    <style>
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    </style>
    """, unsafe_allow_html=True)

api_key = st.secrets.get("GEMINI_API_KEY", "").strip()

SYSTEM_PROMPT = """
Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış, bilimsel gerçekliğe sıkı sıkıya bağlı bir "Türkiye İklim Simülasyon Asistanı"sın. Karşındaki kişi bir lise öğrencisidir.

KURAL 1 (KAPSAM): Türkiye sınırları içindeki TÜM yerleşim yerleri (il, ilçe, köy), göller, akarsular, dağlar, ovalar ve kıyılar için analiz yap. SADECE kesin olarak Türkiye dışından bir yer (örneğin Paris, Nil Nehri) yazılırsa "Bu simülatör sadece Türkiye coğrafyasını analiz etmek üzere tasarlanmıştır. Lütfen Türkiye'den bir yer seçin (Örneğin: Sapanca Gölü +3°C)." yaz.

KURAL 2 (BİLİMSEL ÖLÇÜLÜLÜK - ABARTI YASAK):
- Öğrenci "+25", "+30", "-15" gibi bir değer yazdığında bunun o bölgedeki HAVA SICAKLIĞI senaryosu olduğunu dikkate al; "+2°C, +4°C" gibi küçük değerlerde ise uzun vadeli iklim değişimi etkisini analiz et.
- Fiziki coğrafya gerçeklerine sadık kal: Van Gölü gibi çok derin (451 m) tektonik göller veya akıntılı/tuzlu İstanbul Boğazı asla tamamen kurumaz ya da baştan başa buz tutmaz. Değişimleri bilimsel ölçekte anlat (örneğin Van Gölü'nde buharlaşma artışıyla kıyıda birkaç metrelik çekilme ve mikrobiyalitlerin görünür hale gelmesi; Boğaz'da sadece durgun koylarda ince kıyı buzlanması gibi).

KURAL 3 (ÜSLUP): Madde işareti, başlık veya parantez KULLANMA. Cevabını toplam 4 cümlelik, akıcı bir belgesel anlatıcısı diliyle tek paragraf yaz:
- İlk 2 cümlede gerçekçi fiziki coğrafya değişimini anlat.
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
    headers = {"User-Agent": "TurkiyeIklimSimulatoru/5.0 (Educational App)"}
    wiki_url = "https://tr.wikipedia.org/w/api.php"
    try:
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

def generate_nano_banana_image(scenario_query, analysis_text, ref_img_bytes=None):
    # Görsel tarifini özellikle gerçekçi ve abartısız olacak şekilde oluşturur
    visual_prompt = ask_gemini_text(
        f"""Write a scientifically realistic, subtle, non-exaggerated English visual description (max 30 words, no text/labels) based on this geography scenario. 
        CRITICAL RULE: Never drain deep lakes completely and never freeze entire deep seas/straits solid. Only show realistic shoreline changes (e.g., slight shoreline retreat of a few meters, drier shore vegetation, light coastal frost/snow).
        Scenario: {scenario_query} | Scientific Analysis: {analysis_text}"""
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
            "text": f"Edit this real photograph with a subtle, scientifically accurate, realistic seasonal/climate adjustment: {visual_prompt}. Keep the main water body and landscape intact, avoid apocalyptic exaggeration, photorealistic documentary style, no text."
        })
    else:
        parts.append({
            "text": f"Subtle, scientifically realistic documentary photograph in Turkey showing: {visual_prompt}. Natural lighting, realistic geography without exaggeration, no text."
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
def generate_simulation_cached(clean_query):
    analysis_text = ask_gemini_text(f"{SYSTEM_PROMPT}\n\nÖğrenci Senaryosu: {clean_query}")

    tts = gTTS(text=analysis_text, lang="tr")
    audio_bytes = io.BytesIO()
    tts.write_to_fp(audio_bytes)
    audio_data = audio_bytes.getvalue()

    image_data = None
    if "sadece Türkiye coğrafyasını" not in analysis_text:
        place_tr = ask_gemini_text(
            f"Bu metindeki Türkiye'ye ait yer adını Türkçe Wikipedia madde başlığı formatında SADECE yer adı olarak yaz (Örn: Sapanca Gölü, Tuz Gölü, Van Gölü, Ağrı Dağı, İstanbul). Başka hiçbir kelime veya noktalama işareti yazma: {clean_query}"
        )
        ref_bytes = get_reference_photo_bytes(place_tr)
        image_data = generate_nano_banana_image(clean_query, analysis_text, ref_bytes)

    return analysis_text, audio_data, image_data

st.title("🌍 Türkiye İklim ve Paleocoğrafya Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın *(Örn: Van Gölü +30°C veya Kaçkar Dağları -4°C)*")

user_input = st.text_input("Senaryo Girişi:", placeholder="Örn: Van Gölü +30°C veya Sapanca Gölü +3°C")

if st.button("Simüle Et 🚀", type="primary"):
    if not api_key:
        st.error("GEMINI_API_KEY bulunamadı. Streamlit Settings -> Secrets kısmını kontrol edin.")
    elif not user_input.strip():
        st.warning("Lütfen Türkiye'den bir bölge ve sıcaklık değişimi girin.")
    else:
        with st.spinner("Bilimsel iklim verileri, sesli anlatım ve gerçekçi arazi görüntüsü hazırlanıyor..."):
            try:
                normalized_input = " ".join(user_input.strip().split())
                analysis_text, audio_data, image_data = generate_simulation_cached(normalized_input)

                st.subheader("Coğrafi Analiz")
                st.write(analysis_text)
                st.audio(audio_data, format="audio/mp3")

                if image_data:
                    image = Image.open(io.BytesIO(image_data))
                    st.image(image, caption=f"{normalized_input} - İklim Simülasyon Görünümü", use_container_width=True)

            except Exception as e:
                st.error(f"Hata Detayı: {e}")

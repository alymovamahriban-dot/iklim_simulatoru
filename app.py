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
Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış bir "Türkiye İklim Simülasyon Asistanı"sın. Karşındaki kişi bir lise öğrencisidir.
KURAL 1: Türkiye sınırları içindeki TÜM yerleşim yerleri (il, ilçe, köy, mahalle), göller, akarsular, dağlar, ovalar ve kıyılar için kesinlikle analiz yap. Eğer öğrenci sıcaklık değişimi yazmamışsa (örneğin sadece "Sapanca Gölü" yazmışsa), bunu otomatik olarak "+3°C ısınma senaryosu" kabul ederek analiz et. SADECE kesin olarak Türkiye dışından bir yer (örneğin Paris, Nil Nehri) yazılırsa "Bu simülatör sadece Türkiye coğrafyasını analiz etmek üzere tasarlanmıştır. Lütfen Türkiye'den bir yer seçin (Örneğin: Sapanca Gölü +3°C)." yaz.
KURAL 2: Madde işareti, başlık veya parantez KULLANMA. Cevabını toplam 4 cümlelik, akıcı bir belgesel anlatıcısı diliyle tek paragraf yaz:
- İlk 2 cümlede fiziki coğrafya değişimini (kuruma, tuzlaşma, taşkın veya buzul ilerlemesi, donma) anlat.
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
    # Hata mesajında önerilen en güncel 2026 modellerini sırayla dener
    for model in ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview", "gemini-flash-latest"]:
        try:
            data = call_ai_studio(model, payload)
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            last_err = e
    raise last_err

def get_reference_photo_bytes(place_tr):
    headers = {"User-Agent": "TurkiyeIklimSimulatoru/4.0 (Educational App)"}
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
    visual_prompt = ask_gemini_text(
        f"Write a clear, photorealistic English image generation/editing prompt (max 30 words, no text/labels in image) showing the physical geography climate change effect described here: Scenario: {scenario_query} | Effect: {analysis_text}"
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
            "text": f"Transform this real photograph of the Turkish location to realistically show this climate change scenario while keeping the recognizable geography and terrain: {visual_prompt}. Photorealistic documentary style, no text."
        })
    else:
        parts.append({
            "text": f"Photorealistic aerial landscape photograph in Turkey showing this climate change scenario: {visual_prompt}. Documentary style, natural lighting, no text or watermarks."
        })

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"]}
    }

    # Aktif Nano Banana / Gemini görüntü modellerini sırayla dener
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
            f"Bu metindeki Türkiye'ye ait yer adını Türkçe Wikipedia madde başlığı formatında SADECE yer adı olarak yaz (Örn: Sapanca Gölü, Tuz Gölü, Ağrı Dağı, İstanbul). Başka hiçbir kelime veya noktalama işareti yazma: {clean_query}"
        )
        ref_bytes = get_reference_photo_bytes(place_tr)
        image_data = generate_nano_banana_image(clean_query, analysis_text, ref_bytes)

    return analysis_text, audio_data, image_data

st.title("🌍 Türkiye İklim ve Paleocoğrafya Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın *(Örn: Sapanca Gölü +3.5°C veya Kaçkar Dağları -4°C)*")

user_input = st.text_input("Senaryo Girişi:", placeholder="Örn: Sapanca Gölü +4°C ısınırsa ne olur?")

if st.button("Simüle Et 🚀", type="primary"):
    if not api_key:
        st.error("GEMINI_API_KEY bulunamadı. Streamlit Settings -> Secrets kısmını kontrol edin.")
    elif not user_input.strip():
        st.warning("Lütfen Türkiye'den bir bölge ve sıcaklık değişimi girin.")
    else:
        with st.spinner("İklim verileri, sesli anlatım ve Nano Banana simülasyon görüntüsü hazırlanıyor..."):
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

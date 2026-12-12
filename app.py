import io
import time
import random
import urllib.parse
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

api_key = st.secrets.get("ANTHROPIC_API_KEY", "").strip()

SYSTEM_PROMPT = """
Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış bir "Türkiye İklim Simülasyon Asistanı"sın. Karşındaki kişi bir lise öğrencisidir.
KURAL 1: SADECE Türkiye sınırları içindeki yerler (göl, dağ, ova, şehir) için analiz yap. Türkiye dışından bir yer yazılırsa sadece "Bu simülatör sadece Türkiye coğrafyasını analiz etmek üzere tasarlanmıştır. Lütfen Türkiye'den bir yer seçin (Örneğin: Tuz Gölü +3°C)." yaz.
KURAL 2: Madde işareti, başlık veya parantez KULLANMA. Cevabını toplam 4 cümlelik, akıcı bir belgesel anlatıcısı diliyle tek paragraf yaz:
- İlk 2 cümlede fiziki coğrafya değişimini (kuruma, tuzlaşma veya buzul ilerlemesi, donma) anlat.
- 3. cümlede tarım ve yerel halkın yaşamına etkisini özetle.
- 4. cümlede öğrenciyi düşündüren tek bir kısa devam sorusu sor.
"""

def ask_claude(user_prompt, system_prompt=None):
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    payload = {
        "model": "claude-haiku-4-5-20251001",
        "max_tokens": 500,
        "messages": [{"role": "user", "content": user_prompt}]
    }
    if system_prompt:
        payload["system"] = system_prompt
    res = requests.post(url, headers=headers, json=payload, timeout=30)
    res.raise_for_status()
    return res.json()["content"][0]["text"].strip()

def fetch_wikimedia_fallback(place_query):
    """Yapay zeka sunucusu kapalıysa Wikimedia üzerinden bölgenin gerçek uydu/arazi fotoğrafını getirir."""
    try:
        headers = {"User-Agent": "TurkiyeIklimSimulatoru/1.0 (Educational App)"}
        search_url = "https://commons.wikimedia.org/w/api.php"
        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {place_query} Turkey landscape",
            "gsrnamespace": 6,
            "gsrlimit": 3,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": 800,
            "format": "json"
        }
        r = requests.get(search_url, params=params, headers=headers, timeout=15)
        pages = r.json().get("query", {}).get("pages", {})
        for page in pages.values():
            thumb_url = page.get("imageinfo", [{}])[0].get("thumburl")
            if thumb_url:
                img_r = requests.get(thumb_url, headers=headers, timeout=15)
                if img_r.status_code == 200 and len(img_r.content) > 5000:
                    return img_r.content, "Bölgenin Gerçek Coğrafi Görünümü (Yedek Uydu/Arazi Arşivi)"
    except Exception:
        pass
    return None, ""

@st.cache_data(ttl=3600, show_spinner=False)
def generate_simulation_cached(clean_query):
    # 1. Metin Analizi
    analysis_text = ask_claude(clean_query, system_prompt=SYSTEM_PROMPT)

    # 2. Türkçe Seslendirme
    tts = gTTS(text=analysis_text, lang="tr")
    audio_bytes = io.BytesIO()
    tts.write_to_fp(audio_bytes)
    audio_data = audio_bytes.getvalue()

    # 3. Görsel Üretimi (Tarayıcı User-Agent korumalı + Wikimedia yedekli)
    image_data = None
    image_caption = f"{clean_query} - Simülasyon Arazi Görünümü"

    if "sadece Türkiye coğrafyasını" not in analysis_text:
        img_prompt = ask_claude(
            f"Create a 12-word photorealistic aerial landscape prompt in English depicting this Turkish climate scenario, no text: {clean_query}"
        )
        encoded_prompt = urllib.parse.quote(img_prompt)
        browser_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        }

        for attempt in range(2):
            unique_seed = random.randint(1000, 999999)
            img_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=768&height=432&nologo=true&seed={unique_seed}"
            try:
                img_response = requests.get(img_url, headers=browser_headers, timeout=25)
                if img_response.status_code == 200 and len(img_response.content) > 8000:
                    image_data = img_response.content
                    break
            except Exception:
                pass
            time.sleep(1.5)

        # Eğer yapay zeka çizim sunucusu engellediyse/meşgulse otomatik olarak o yerin gerçek coğrafi fotoğrafını getir
        if not image_data:
            place_en = ask_claude(f"Extract ONLY the English geographical location name in Turkey from this text (e.g., Lake Tuz, Mount Ararat, Istanbul): {clean_query}")
            image_data, fallback_cap = fetch_wikimedia_fallback(place_en)
            if image_data:
                image_caption = f"{clean_query} - {fallback_cap}"

    return analysis_text, audio_data, image_data, image_caption

st.title("🌍 Türkiye İklim ve Paleocoğrafya Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın *(Örn: Tuz Gölü +3.5°C veya Kaçkar Dağları -4°C)*")

user_input = st.text_input("Senaryo Girişi:", placeholder="Örn: Beyşehir Gölü +4°C ısınırsa ne olur?")

if st.button("Simüle Et 🚀", type="primary"):
    if not api_key:
        st.error("ANTHROPIC_API_KEY bulunamadı. Streamlit Settings -> Secrets kısmını kontrol edin.")
    elif not user_input.strip():
        st.warning("Lütfen Türkiye'den bir bölge ve sıcaklık değişimi girin.")
    else:
        with st.spinner("İklim verileri, sesli anlatım ve arazi görüntüsü hazırlanıyor..."):
            try:
                normalized_input = " ".join(user_input.strip().split())
                analysis_text, audio_data, image_data, image_caption = generate_simulation_cached(normalized_input)

                st.subheader("Coğrafi Analiz")
                st.write(analysis_text)
                
                # autoplay kaldırıldı: Sadece öğrenci oynat tuşuna basınca ses açılır
                st.audio(audio_data, format="audio/mp3")

                if image_data:
                    image = Image.open(io.BytesIO(image_data))
                    st.image(image, caption=image_caption, use_container_width=True)

            except Exception as e:
                st.error(f"Bir hata oluştu: {e}")

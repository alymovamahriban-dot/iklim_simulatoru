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

# Aynı sorgu tekrar girilirse sunucuyu yormadan anında hafızadan getirir
@st.cache_data(ttl=3600, show_spinner=False)
def generate_simulation_cached(clean_query):
    # 1. Metin Analizi
    analysis_text = ask_claude(clean_query, system_prompt=SYSTEM_PROMPT)

    # 2. Türkçe Seslendirme
    tts = gTTS(text=analysis_text, lang="tr")
    audio_bytes = io.BytesIO()
    tts.write_to_fp(audio_bytes)
    audio_data = audio_bytes.getvalue()

    # 3. Uydu / Arazi Görseli (Çoklu Model & Tekrar Deneme Korumalı)
    image_data = None
    if "sadece Türkiye coğrafyasını" not in analysis_text:
        img_prompt = ask_claude(
            f"Create a 14-word photorealistic aerial landscape prompt in English specifically depicting this Turkish climate impact (no text, no labels): Scenario: {clean_query} | Effect: {analysis_text}"
        )
        encoded_prompt = urllib.parse.quote(img_prompt)
        
        # Yoğunluk anında farklı görsel motorlarına otomatik geçiş yapar
        img_models = ["flux", "turbo", "flux-realism"]
        for attempt in range(3):
            model_choice = img_models[attempt % len(img_models)]
            unique_seed = random.randint(1000, 999999)
            img_url = (
                f"https://image.pollinations.ai/prompt/{encoded_prompt}"
                f"?width=768&height=432&model={model_choice}&nologo=true&seed={unique_seed}"
            )
            try:
                img_response = requests.get(img_url, timeout=35)
                if img_response.status_code == 200 and len(img_response.content) > 5000:
                    image_data = img_response.content
                    break
            except Exception:
                pass
            time.sleep(2 + attempt)  # Sıkışıklığı açmak için kısa bekleme

    return analysis_text, audio_data, image_data

st.title("🌍 Türkiye İklim ve Paleocoğrafya Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın *(Örn: Tuz Gölü +3.5°C veya Kaçkar Dağları -4°C)*")

user_input = st.text_input("Senaryo Girişi:", placeholder="Örn: Beyşehir Gölü +4°C ısınırsa ne olur?")

if st.button("Simüle Et 🚀", type="primary"):
    if not api_key:
        st.error("ANTHROPIC_API_KEY bulunamadı. Streamlit Settings -> Secrets kısmını kontrol edin.")
    elif not user_input.strip():
        st.warning("Lütfen Türkiye'den bir bölge ve sıcaklık değişimi girin.")
    else:
        with st.spinner("İklim verileri, sesli anlatım ve uydu görüntüsü hazırlanıyor..."):
            try:
                normalized_input = " ".join(user_input.strip().split())
                analysis_text, audio_data, image_data = generate_simulation_cached(normalized_input)

                st.subheader("Coğrafi Analiz")
                st.write(analysis_text)
                st.audio(audio_data, format="audio/mp3", autoplay=True)

                if image_data:
                    image = Image.open(io.BytesIO(image_data))
                    st.image(image, caption=f"{normalized_input} - Simülasyon Arazi Görünümü", use_container_width=True)
                elif "sadece Türkiye coğrafyasını" not in analysis_text:
                    st.info("Görsel sunucusu geçici olarak meşgul, lütfen birkaç saniye sonra tekrar 'Simüle Et' butonuna basın.")

            except Exception as e:
                st.error(f"Bir hata oluştu: {e}")

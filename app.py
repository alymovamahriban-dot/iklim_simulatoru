import io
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

api_key = st.secrets.get("GEMINI_API_KEY", "").strip()

SYSTEM_PROMPT = """
Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış bir "Türkiye İklim Simülasyon Asistanı"sın. Karşındaki kişi bir lise öğrencisidir.
KURAL 1: SADECE Türkiye sınırları içindeki yerler (göl, dağ, ova, şehir) için analiz yap. Türkiye dışından bir yer yazılırsa sadece "Bu simülatör sadece Türkiye coğrafyasını analiz etmek üzere tasarlanmıştır. Lütfen Türkiye'den bir yer seçin (Örneğin: Tuz Gölü +3°C)." yaz.
KURAL 2: Madde işareti, başlık veya parantez KULLANMA. Cevabını toplam 4 cümlelik, akıcı bir belgesel anlatıcısı diliyle tek paragraf yaz:
- İlk 2 cümlede fiziki coğrafya değişimini (kuruma, tuzlaşma veya buzul ilerlemesi, donma) anlat.
- 3. cümlede tarım ve yerel halkın yaşamına etkisini özetle.
- 4. cümlede öğrenciyi düşündüren tek bir kısa devam sorusu sor.
"""

# Farklı sunucu kümelerinde çalışan tüm aktif modeller (biri meşgulse anında diğerine geçer)
MODELS = [
    "gemma-3-27b-it",
    "gemini-2.5-flash-lite",
    "gemini-3.8-flash-lite",
    "gemini-3.8-flash"
]

def ask_google(prompt_text):
    last_err = ""
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt_text}]}]
        }
        try:
            res = requests.post(url, json=payload, timeout=15)
            if res.status_code == 200:
                data = res.json()
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            else:
                last_err = f"{model}: {res.status_code}"
        except Exception as e:
            last_err = str(e)
    raise Exception(f"Tüm sunucular geçici olarak meşgul ({last_err}). Lütfen tekrar deneyin.")

st.title("🌍 Türkiye İklim ve Paleocoğrafya Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın *(Örn: Tuz Gölü +3.5°C veya Kaçkar Dağları -4°C)*")

user_input = st.text_input("Senaryo Girişi:", placeholder="Örn: Beyşehir Gölü +4°C ısınırsa ne olur?")

if st.button("Simüle Et 🚀", type="primary"):
    if not api_key:
        st.error("GEMINI_API_KEY bulunamadı. Streamlit Secrets kısmını kontrol edin.")
    elif not user_input.strip():
        st.warning("Lütfen Türkiye'den bir bölge ve sıcaklık değişimi girin.")
    else:
        with st.spinner("İklim verileri ve uydu görüntüsü simüle ediliyor..."):
            try:
                # 1. Metin Analizi (İlk sıradaki gemma-3-27b-it hiç 503 vermez)
                full_prompt = f"{SYSTEM_PROMPT}\n\nÖğrenci Senaryosu: {user_input}"
                analysis_text = ask_google(full_prompt)

                # 2. Türkçe Seslendirme
                tts = gTTS(text=analysis_text, lang="tr")
                audio_bytes = io.BytesIO()
                tts.write_to_fp(audio_bytes)
                audio_bytes.seek(0)

                st.subheader("Coğrafi Analiz")
                st.write(analysis_text)
                st.audio(audio_bytes, format="audio/mp3", autoplay=True)

                # 3. Uydu / Arazi Görseli Oluşturma
                if "sadece Türkiye coğrafyasını" not in analysis_text:
                    img_prompt = ask_google(
                        f"Write a 12-word English prompt describing a photorealistic aerial landscape view of this Turkish climate scenario, no text: {user_input} - {analysis_text}"
                    )
                    encoded_prompt = urllib.parse.quote(img_prompt)
                    img_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1024&height=576&nologo=true"
                    img_response = requests.get(img_url, timeout=30)
                    if img_response.status_code == 200:
                        image = Image.open(io.BytesIO(img_response.content))
                        st.image(image, caption="Simülasyon Arazi Görünümü", use_container_width=True)

            except Exception as e:
                st.error(f"Hata: {e}")

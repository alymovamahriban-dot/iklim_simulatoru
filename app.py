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

api_key = st.secrets.get("GEMINI_API_KEY", "").strip()

SYSTEM_PROMPT = (
    "Sen Türkiye Yüzyılı Maarif Modeli Coğrafya dersi için tasarlanmış, "
    "bilimsel gerçekliğe bağlı bir Türkiye İklim Simülatörüsün. "
    "Sadece Türkiye sınırları içindeki yerler için analiz yap. "
    "Türkiye dışı yer yazılırsa sadece 'Bu simülatör sadece Türkiye "
    "coğrafyasını analiz etmek üzere tasarlanmıştır.' yaz. "
    "Girilen sıcaklığın meteorolojik gerçekliğine sadık kal. "
    "Örneğin -12°C soğuk bir kış günüdür: kar ve kırağı oluşur ancak "
    "derin göller buzla kaplanmaz. +25°C/+30°C normal yaz günüdür. "
    "Madde işareti veya başlık kullanma. Toplam 4 cümlelik tek paragraf yaz: "
    "İlk 2 cümlede arazi ve iklim durumunu, 3. cümlede tarım ve halka etkisini, "
    "4. cümlede öğrenciye tek bir kısa devam sorusu sor."
)


def call_ai(model_name, payload):
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + model_name
        + ":generateContent?key="
        + api_key
    )
    res = requests.post(url, json=payload, timeout=60)
    if res.status_code != 200:
        raise Exception(f"HTTP {res.status_code}: {res.text[:200]}")
    return res.json()


def ask_text(prompt_text):
    payload = {"contents": [{"parts": [{"text": prompt_text}]}]}
    models = [
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-flash-latest",
    ]
    last_err = None
    for m in models:
        try:
            data = call_ai(m, payload)
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as e:
            last_err = e
    raise last_err


def get_ref_photo(place_tr):
    headers = {"User-Agent": "TurkiyeIklimSimulatoru/13.0"}
    try:
        r = requests.get(
            "https://tr.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "titles": place_tr,
                "redirects": 1,
                "prop": "pageimages",
                "piprop": "thumbnail",
                "pithumbsize": 800,
                "format": "json",
            },
            headers=headers,
            timeout=10,
        )
        pages = r.json().get("query", {}).get("pages", {})
        for pid, page in pages.items():
            if pid != "-1":
                u = page.get("thumbnail", {}).get("source", "")
                if u.lower().endswith((".jpg", ".jpeg")):
                    ir = requests.get(u, headers=headers, timeout=10)
                    if ir.status_code == 200 and len(ir.content) > 10000:
                        return ir.content
    except Exception:
        pass
    return None


def make_image(query, ref_bytes):
    vp = ask_text(
        "Convert this Turkish geography scenario into a realistic, "
        "non-exaggerated documentary photo description (max 30 words, no text). "
        "Between -15C and -1C: light snow, UNFROZEN water, no blizzard. "
        "Between 0C and +15C: cool day, no snow. "
        "Between +16C and +34C: normal sunny day, green landscape. "
        "Above +35C: hot sunny day, slightly dry grass. "
        "Scenario: " + query
    )
    parts = []
    if ref_bytes:
        b64 = base64.b64encode(ref_bytes).decode("utf-8")
        parts.append({"inlineData": {"mimeType": "image/jpeg", "data": b64}})
        parts.append({
            "text": "Keep exact terrain intact. Apply subtle realistic weather: " + vp
        })
    else:
        parts.append({
            "text": "Realistic documentary photo in Turkey: " + vp + ". No text."
        })

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE"]},
    }
    for m in ["gemini-2.5-flash-image", "gemini-2.0-flash-exp-image-generation"]:
        try:
            data = call_ai(m, payload)
            for c in data.get("candidates", []):
                for p in c.get("content", {}).get("parts", []):
                    inl = p.get("inlineData") or p.get("inline_data")
                    if inl and "data" in inl:
                        return base64.b64decode(inl["data"])
        except Exception:
            pass
    return None


@st.cache_data(ttl=3600, show_spinner=False)
def run_sim(q):
    text = ask_text(SYSTEM_PROMPT + "\n\nSenaryo: " + q)
    img = None
    if "sadece Türkiye coğrafyasını" not in text:
        place = ask_text(
            "Bu metindeki Türkiye yer adını Wikipedia başlığı olarak "
            "SADECE yer adı şeklinde yaz: " + q
        )
        ref = get_ref_photo(place)
        img = make_image(q, ref)
    tts = gTTS(text=text, lang="tr")
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    return text, buf.getvalue(), img


st.title("🌿 Türkiye İklim Simülatörü")
st.write("Türkiye'den bir göl, dağ, ova veya şehir adı ile sıcaklık senaryosu yazın")

user_input = st.text_input(
    "Senaryo Girişi:",
    placeholder="Örn: Sapanca Gölü -12°C veya Antalya +35°C",
)

if st.button("Simüle Et 🚀", type="primary"):
    if not api_key:
        st.error("GEMINI_API_KEY bulunamadı.")
    elif not user_input.strip():
        st.warning("Lütfen Türkiye'den bir bölge ve sıcaklık girin.")
    else:
        with st.spinner("İklim verileri ve görsel hazırlanıyor..."):
            try:
                q = " ".join(user_input.strip().split())
                text, audio, img = run_sim(q)
                st.subheader("Coğrafi Analiz")
                st.write(text)
                st.audio(audio, format="audio/mp3")
                if img:
                    st.image(
                        Image.open(io.BytesIO(img)),
                        caption=q + " - İklim Görünümü",
                        use_container_width=True,
                    )
            except Exception as e:
                st.error(f"Hata Detayı: {e}")

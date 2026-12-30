import io

import streamlit as st
from gtts import gTTS

st.set_page_config(page_title="Voice — NEXUS AI", page_icon="🎙️", layout="wide")
st.markdown("""
<style>
  .main { background-color: #0B0F1A; }
  [data-testid="stSidebar"] { background-color: #0A0E18; }
</style>
""", unsafe_allow_html=True)

st.markdown("# 🎙️ Voice Output (TTS)")
st.caption("Generate speech from text — free via Google TTS. STT input coming in v2.")

text = st.text_area("Text to speak", height=140, placeholder="Type something...")
lang = st.selectbox("Language", ["en", "hi", "mr"], index=0)

if st.button("🔊 Generate Speech", type="primary"):
    if not text.strip():
        st.warning("Enter text first.")
    else:
        try:
            tts = gTTS(text=text, lang=lang)
            buf = io.BytesIO()
            tts.write_to_fp(buf)
            st.audio(buf.getvalue(), format="audio/mp3")
        except Exception as e:
            st.error(f"TTS failed: {e}")
import os
import requests
from dotenv import load_dotenv

# 1. Local .env load karo (agar file exist karti hai)
load_dotenv()

# 2. Cloud compatibility:
#    Streamlit Cloud Secrets -> Environment Variables
#    Render pe already env vars hote hain, isliye ye skip ho jayega
try:
    import streamlit as st
    for k, v in st.secrets.items():
        os.environ.setdefault(str(k), str(v))
except Exception:
    pass


def _ollama_running():
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=1)
        return r.status_code == 200
    except Exception:
        return False


PROVIDERS = {
    "groq": {
        "api_key_env": "GROQ_API_KEY",
        "models": {
            "gpt-oss-120b": {
                "litellm_model": "groq/openai/gpt-oss-120b",
                "context_window": 131072,
                "ref_input_price": 0.15,
                "ref_output_price": 0.75,
                "display": "GPT-OSS 120B (Groq Free)",
            },
            "qwen3.8-27b": {
                "litellm_model": "groq/qwen/qwen3.8-27b",
                "context_window": 131072,
                "ref_input_price": 0.10,
                "ref_output_price": 0.30,
                "display": "Qwen3.8 27B (Groq Free)",
            },
        },
    },
    "gemini": {
        "api_key_env": "GEMINI_API_KEY",
        "models": {
            "gemini-2.0-flash": {
                "litellm_model": "gemini/gemini-2.0-flash",
                "context_window": 1048576,
                "ref_input_price": 0.10,
                "ref_output_price": 0.40,
                "display": "Gemini 2.0 Flash (Google Free)",
            },
        },
    },
    "openrouter": {
        "api_key_env": "OPENROUTER_API_KEY",
        "models": {
            "gemma-4-31b-free": {
                "litellm_model": "openrouter/google/gemma-4-31b-it:free",
                "context_window": 262144,
                "ref_input_price": 0.0,
                "ref_output_price": 0.0,
                "display": "Gemma 4 31B (OpenRouter Free)",
            },
            "nemotron-3.5-super-vl-free": {
                "litellm_model": "openrouter/nvidia/nemotron-3.5-super-vl:free",
                "context_window": 1048576,
                "ref_input_price": 0.0,
                "ref_output_price": 0.0,
                "display": "Nemotron 3.5 Super VL (OpenRouter Free)",
            },
        },
    },
    "ollama": {
        "api_key_env": None,
        "models": {
            "llama3.2": {
                "litellm_model": "ollama/llama3.2",
                "context_window": 131072,
                "ref_input_price": 0.0,
                "ref_output_price": 0.0,
                "display": "Llama 3.2 (Local Ollama)",
            },
        },
    },
}


def get_available_providers():
    available = []
    for prov, info in PROVIDERS.items():
        if prov == "ollama":
            if _ollama_running():
                available.append(prov)
        elif info["api_key_env"] is None or os.getenv(info["api_key_env"]):
            available.append(prov)
    return available
import time
from nexus.providers import PROVIDERS, get_available_providers

COOLDOWN_SECONDS = 60
ERROR_THRESHOLD = 3

_circuit_state = {}


def is_provider_available(provider):
    state = _circuit_state.get(provider)
    if not state:
        return True
    return time.time() >= state.get("cooldown_until", 0)


def record_success(provider):
    if provider in _circuit_state:
        _circuit_state[provider]["error_count"] = 0


def record_failure(provider):
    state = _circuit_state.setdefault(
        provider, {"cooldown_until": 0, "error_count": 0}
    )
    state["error_count"] += 1
    if state["error_count"] >= ERROR_THRESHOLD:
        state["cooldown_until"] = time.time() + COOLDOWN_SECONDS
        state["error_count"] = 0


def get_fallback_chain(primary_provider, primary_model):
    chain = [(primary_provider, primary_model)]
    available = get_available_providers()
    order = ["groq", "gemini", "openrouter", "ollama"]
    for p in order:
        if p == primary_provider or p not in available or p not in PROVIDERS:
            continue
        first_model = next(iter(PROVIDERS[p]["models"].keys()))
        chain.append((p, first_model))
    return chain


def get_provider_health():
    return dict(_circuit_state)
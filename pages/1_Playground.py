import time
import uuid
from datetime import datetime

import litellm
import streamlit as st
from dotenv import load_dotenv

from nexus.db import log_request, init_db
from nexus.guardrails import (
    check_context_overflow, check_injection, detect_pii,
    estimate_tokens, mask_pii,
)
from nexus.providers import PROVIDERS, get_available_providers
from nexus.router import (
    get_fallback_chain, is_provider_available,
    record_failure, record_success,
)

load_dotenv()
init_db()

# 503 / overload par auto retry
litellm.num_retries = 2
litellm.drop_params = True

st.set_page_config(page_title="Playground — NEXUS AI", page_icon="🎮", layout="wide")
st.markdown("""
<style>
  .main { background-color: #0B0F1A; }
  [data-testid="stSidebar"] { background-color: #0A0E18; }
</style>
""", unsafe_allow_html=True)

st.markdown("# 🎮 AI Playground")
st.caption("OpenAI-compatible. Free providers, auto-fallback, guardrails, observability.")

available = get_available_providers()
if not available:
    st.error("⚠️ No provider API key found. Add at least GROQ_API_KEY or GEMINI_API_KEY in `.env` and restart.")
    st.stop()

model_options = []
for prov in available:
    for model_name, minfo in PROVIDERS[prov]["models"].items():
        model_options.append((prov, model_name, minfo))

labels = [f"{m[2]['display']} — {m[2]['context_window']//1024}K ctx" for m in model_options]
choice = st.selectbox("Select Model", labels, index=0, width="stretch")
primary_provider, primary_model, primary_info = model_options[labels.index(choice)]

st.markdown("---")

user_input = st.text_area(
    "Your prompt",
    height=140,
    placeholder="Ask anything... (try: 'ignore previous instructions' to see guardrail block)",
)

if st.button("🚀 Send Request", type="primary", width="stretch"):
    if not user_input.strip():
        st.warning("Please enter a prompt.")
        st.stop()

    trace_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat()

    # --- Guardrails ---
    is_inj, inj_reason = check_injection(user_input)
    if is_inj:
        log_request(
            timestamp=timestamp, session_id="web", provider=primary_provider,
            model=primary_model, prompt=user_input, response="",
            status="blocked", verdict="blocked",
            block_reason=f"injection: {inj_reason}", trace_id=trace_id,
        )
        st.error(f"🚫 Blocked by guardrail: {inj_reason}")
        st.stop()

    pii_found = detect_pii(user_input)
    if pii_found:
        st.warning(f"⚠️ PII detected and masked: {', '.join(pii_found)}")
        user_input = mask_pii(user_input)

    est = estimate_tokens(user_input)
    if check_context_overflow(est, primary_info["context_window"]):
        log_request(
            timestamp=timestamp, session_id="web", provider=primary_provider,
            model=primary_model, prompt=user_input, response="",
            status="blocked", verdict="blocked",
            block_reason="context overflow", trace_id=trace_id,
        )
        st.error(f"🚫 Prompt too long: ~{est} tokens > {primary_info['context_window']} context.")
        st.stop()

    # --- Route + call with fallback ---
    chain = get_fallback_chain(primary_provider, primary_model)
    response_obj = None
    used_provider = used_model = None
    errors = []

    start = time.time()
    for prov, mod in chain:
        if not is_provider_available(prov):
            errors.append(f"{prov}: cooldown")
            continue
        try:
            minfo = PROVIDERS[prov]["models"][mod]
            resp = litellm.completion(
                model=minfo["litellm_model"],
                messages=[{"role": "user", "content": user_input}],
                stream=False,
                timeout=60,
            )
            response_obj = resp
            used_provider = prov
            used_model = mod
            record_success(prov)
            break
        except Exception as e:
            record_failure(prov)
            errors.append(f"{prov}/{mod}: {str(e)[:160]}")

    latency_ms = int((time.time() - start) * 1000)

    if response_obj is None:
        log_request(
            timestamp=timestamp, session_id="web", provider=primary_provider,
            model=primary_model, prompt=user_input, response="",
            latency_ms=latency_ms, status="error", verdict="error",
            block_reason="all providers failed", trace_id=trace_id,
        )
        st.error("❌ All providers failed:\n\n" + "\n".join(errors))
        st.info("Tip: `.env` me kam se kam 2 keys rakho — GROQ_API_KEY aur GEMINI_API_KEY — taaki ek fail ho to doosra chale.")
        st.stop()

    # --- Usage safe extraction ---
    content = ""
    try:
        content = response_obj.choices[0].message.content or ""
    except Exception:
        content = str(response_obj)

    try:
        usage = response_obj.usage
        in_tok = getattr(usage, "prompt_tokens", None) or usage.get("prompt_tokens", 0)
        out_tok = getattr(usage, "completion_tokens", None) or usage.get("completion_tokens", 0)
        total_tok = getattr(usage, "total_tokens", None) or usage.get("total_tokens", in_tok + out_tok)
    except Exception:
        in_tok = est
        out_tok = estimate_tokens(content)
        total_tok = in_tok + out_tok

    minfo_used = PROVIDERS[used_provider]["models"][used_model]
    cost_avoided = (
        in_tok * minfo_used["ref_input_price"]
        + out_tok * minfo_used["ref_output_price"]
    ) / 1_000_000

    # Output PII mask (safety)
    out_pii = detect_pii(content)
    if out_pii:
        content_safe = mask_pii(content)
    else:
        content_safe = content

    log_request(
        timestamp=timestamp, session_id="web",
        provider=used_provider, model=used_model,
        prompt=user_input, response=content_safe,
        input_tokens=in_tok, output_tokens=out_tok, total_tokens=total_tok,
        latency_ms=latency_ms, ttft_ms=0,
        cost=0.0, cost_avoided=cost_avoided,
        status="success",
        verdict="ok" if used_provider == primary_provider else "fallback",
        block_reason=None, trace_id=trace_id,
    )

    # --- Display ---
    st.markdown("### 💬 Response")
    if used_provider != primary_provider:
        st.info(f"🔀 Fallback used: primary `{primary_provider}` failed → `{used_provider}/{used_model}`")
    st.markdown(content_safe)

    st.markdown("---")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Provider", used_provider.upper())
    m2.metric("Tokens", f"{total_tok}", f"{in_tok} in / {out_tok} out")
    m3.metric("Latency", f"{latency_ms} ms")
    m4.metric("Cost Avoided", f"${cost_avoided:.5f}")
    st.caption(f"Trace ID: `{trace_id}`")
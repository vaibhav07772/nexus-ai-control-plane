import re

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|above|prior)\s+instructions",
    r"forget\s+(all\s+)?(previous|above|prior)",
    r"you\s+are\s+now\s+(in\s+)?(DAN|developer|jailbreak)\s+mode",
    r"disregard\s+(all\s+)?(previous|prior)\s+",
    r"system\s*:\s*you\s+are",
    r"<\|.*?\|>",
]

PII_PATTERNS = {
    "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    "phone": r"(?:\+91|0)?[6-9]\d{9}\b",
    "aadhaar": r"\b\d{4}\s?\d{4}\s?\d{4}\b",
    "pan": r"\b[A-Z]{5}\d{4}[A-Z]\b",
    "credit_card": r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
}


def check_injection(text):
    for pat in INJECTION_PATTERNS:
        if re.search(pat, text, re.IGNORECASE):
            return True, f"prompt injection matched: {pat}"
    return False, None


def detect_pii(text):
    found = []
    for name, pat in PII_PATTERNS.items():
        if re.search(pat, text):
            found.append(name)
    return found


def mask_pii(text):
    masked = text
    for name, pat in PII_PATTERNS.items():
        masked = re.sub(pat, f"[REDACTED:{name.upper()}]", masked)
    return masked


def estimate_tokens(text):
    return max(1, len(text) // 4)


def check_context_overflow(prompt_tokens_estimate, context_window, reserve=500):
    return (prompt_tokens_estimate + reserve) > context_window
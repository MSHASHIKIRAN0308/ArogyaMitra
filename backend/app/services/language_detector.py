"""
Automatic Conversation Language Detection Service.

Independently detects the language and script style of each incoming user message:
- 'te'    : Telugu script (తెలుగు)
- 'te_en' : Telugu-English mixed (Teluglish / Romanized Telugu + English)
- 'en'    : English
- 'auto'  : Short/ambiguous acknowledgements or other languages (let Gemini match directly)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

DetectedLanguage = Literal["en", "te", "te_en", "auto"]

# Common Romanized Telugu (Teluglish) words & grammatical markers
TELUGLISH_MARKERS = {
    "ante",
    "enti",
    "entidi",
    "enduku",
    "ela",
    "epudu",
    "ekkada",
    "evaru",
    "cheppu",
    "cheppandi",
    "cheyali",
    "cheyyali",
    "vadali",
    "vaadali",
    "veskovali",
    "theeskovali",
    "tisukovali",
    "undi",
    "unnadi",
    "ledu",
    "kaadu",
    "kadu",
    "avunu",
    "naku",
    "naaku",
    "naa",
    "mee",
    "meeru",
    "nenu",
    "gurinchi",
    "kosam",
    "tharvata",
    "tarvata",
    "mundu",
    "kani",
    "kaani",
    "matralu",
    "mandulu",
    "roju",
    "rojulu",
    "jwaram",
    "noppi",
    "raktham",
    "arogyam",
    "chudandi",
    "ivvandi",
    "ardham",
    "artham",
    "kavalante",
    "vastundi",
    "vundi",
    "undhi",
    "chestundi",
    "chesindi",
    "unnayi",
    "unna",
    "avutundi",
    "avuthundi",
    "cheppandi",
    "cheyyi",
    "pettandi",
}

AMBIGUOUS_SHORT_TOKENS = {
    "ok",
    "okay",
    "yes",
    "no",
    "hi",
    "hello",
    "hey",
    "thanks",
    "thank you",
    "hmm",
    "k",
    "?",
}


@dataclass(frozen=True)
class LanguageDetectionResult:
    language: DetectedLanguage
    db_language: Literal["en", "te"]
    reason: str


def detect_message_language(message: str) -> LanguageDetectionResult:
    """
    Detect the response language style from the user's latest message.

    Returns:
        LanguageDetectionResult with `language` ('en', 'te', 'te_en', 'auto')
        and `db_language` ('en' or 'te' for PostgreSQL CHECK constraint).
    """
    text = (message or "").strip()
    if not text:
        return LanguageDetectionResult("auto", "en", "empty_or_whitespace")

    lower = re.sub(r"\s+", " ", text.lower()).strip()
    if lower in AMBIGUOUS_SHORT_TOKENS or len(re.findall(r"[A-Za-z\u0C00-\u0C7F]+", text)) == 0:
        return LanguageDetectionResult("auto", "en", "ambiguous_or_short")

    # Count Telugu Unicode characters (U+0C00 - U+0C7F) and Latin letters
    telugu_chars = len(re.findall(r"[\u0C00-\u0C7F]", text))
    latin_chars = len(re.findall(r"[A-Za-z]", text))

    if telugu_chars > 0:
        # Pure Telugu script (or Telugu script with minor embedded English medical terms)
        if latin_chars == 0 or telugu_chars >= latin_chars * 0.5:
            return LanguageDetectionResult("te", "te", "telugu_script")
        return LanguageDetectionResult("te_en", "te", "mixed_telugu_script_and_english")

    # Check for Romanized Telugu (Teluglish) words alongside English
    words = re.findall(r"[a-z]+", lower)
    teluglish_hits = sum(1 for w in words if w in TELUGLISH_MARKERS)
    if teluglish_hits >= 1:
        return LanguageDetectionResult("te_en", "en", "teluglish_detected")

    # Non-Latin, non-Telugu scripts (Hindi, Tamil, etc.) -> let Gemini match user's language
    non_ascii_letters = len(re.findall(r"[^\x00-\x7F]", text))
    if non_ascii_letters > 0 and latin_chars < non_ascii_letters:
        return LanguageDetectionResult("auto", "en", "other_script")

    return LanguageDetectionResult("en", "en", "english_text")

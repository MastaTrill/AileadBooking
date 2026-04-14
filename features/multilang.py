import os

from dotenv import load_dotenv

load_dotenv()

try:
    from google import genai as _google_genai  # type: ignore
except Exception:
    _google_genai = None

_gemini_client = None
if _google_genai and os.getenv("GEMINI_API_KEY"):
    try:
        _gemini_client = _google_genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    except Exception:
        _gemini_client = None

try:
    from googletrans import Translator

    _translator = Translator()
except Exception:
    _translator = None


def _candidate_models() -> list[str]:
    preferred = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-001").strip()
    models = [
        preferred,
        "gemini-2.0-flash-001",
        "gemini-2.0-flash",
        "gemini-flash-latest",
    ]
    unique: list[str] = []
    for m in models:
        if m and m not in unique:
            unique.append(m)
    return unique


def _gemini_generate(prompt: str) -> str | None:
    if not _gemini_client:
        return None

    for model_name in _candidate_models():
        try:
            response = _gemini_client.models.generate_content(
                model=model_name, contents=prompt
            )
            text = getattr(response, "text", None)
            if text:
                return text
        except Exception:
            continue
    return None


def detect_language(text):
    detected = _gemini_generate(
        f"Detect the ISO 639-1 language code for this text: {text}\nOnly output the 2-letter code."
    )
    if detected:
        lang = detected.strip().split()[0].lower()
        if len(lang) == 2:
            return lang

    if _translator:
        try:
            return _translator.detect(text).lang
        except Exception:
            pass
    return "en"


def translate_text(text, target_lang):
    translated = _gemini_generate(f"Translate this text to {target_lang}: {text}")
    if translated:
        return translated.strip()

    if _translator:
        try:
            return _translator.translate(text, dest=target_lang).text
        except Exception:
            pass
    return text

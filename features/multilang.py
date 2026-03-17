# Multi-language support module using Gemini (Google Generative AI) with googletrans fallback
import os
from dotenv import load_dotenv

load_dotenv()

try:
    from google import genai

    _gemini_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
except ImportError:
    _gemini_client = None

try:
    from googletrans import Translator

    _translator = Translator()
except ImportError:
    _translator = None


def detect_language(text):
    # Try Gemini first
    if _gemini_client:
        try:
            prompt = f"Detect the ISO 639-1 language code for this text: {text}\nOnly output the 2-letter code."
            response = _gemini_client.models.generate_content(
                model="gemini-1.5-flash", contents=prompt
            )
            if response and response.text:
                lang = response.text.strip().split()[0]
                if len(lang) == 2:
                    return lang
        except (AttributeError, ValueError, TypeError):
            pass
    # Fallback to googletrans
    if _translator:
        try:
            lang = _translator.detect(text).lang
            return lang
        except (AttributeError, ValueError, TypeError):
            pass
    return "en"


def translate_text(text, target_lang):
    # Try Gemini first
    if _gemini_client:
        try:
            prompt = f"Translate this text to {target_lang}: {text}"
            response = _gemini_client.models.generate_content(
                model="gemini-1.5-flash", contents=prompt
            )
            if response and response.text:
                return response.text.strip()
        except (AttributeError, ValueError, TypeError):
            pass
    # Fallback to googletrans
    if _translator:
        try:
            translated = _translator.translate(text, dest=target_lang)
            return translated.text
        except (AttributeError, ValueError, TypeError):
            pass
    return text

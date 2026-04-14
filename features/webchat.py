import os

from dotenv import load_dotenv

from features.multilang import detect_language, translate_text

load_dotenv()


def _candidate_models() -> list[str]:
    preferred = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-001").strip()
    candidates = [
        preferred,
        "gemini-2.0-flash-001",
        "gemini-2.0-flash",
        "gemini-flash-latest",
    ]
    deduped: list[str] = []
    for model_name in candidates:
        if model_name and model_name not in deduped:
            deduped.append(model_name)
    return deduped


def _generate_with_google_genai(prompt: str, api_key: str) -> str | None:
    debug_errors: list[str] = []
    try:
        from google import genai as google_genai  # type: ignore

        client = google_genai.Client(api_key=api_key)
        for model_name in _candidate_models():
            try:
                response = client.models.generate_content(
                    model=model_name, contents=prompt
                )
                text = getattr(response, "text", None)
                if text:
                    return text
            except Exception as exc:
                debug_errors.append(f"google.genai {model_name}: {exc}")
                continue
        if (
            os.getenv("GEMINI_DEBUG", "").lower() in {"1", "true", "yes"}
            and debug_errors
        ):
            return "[AI model not available] " + " | ".join(debug_errors[:2])
        return None
    except Exception as exc:
        if os.getenv("GEMINI_DEBUG", "").lower() in {"1", "true", "yes"}:
            return f"[AI model not available] google.genai import/init: {exc}"
        return None


def _generate_with_google_generativeai(prompt: str, api_key: str) -> str | None:
    debug_errors: list[str] = []
    try:
        import google.generativeai as google_generativeai  # type: ignore

        google_generativeai.configure(api_key=api_key)
        for model_name in _candidate_models():
            try:
                model = google_generativeai.GenerativeModel(model_name)
                response = model.generate_content(prompt)
                text = getattr(response, "text", None)
                if text:
                    return text
            except Exception as exc:
                debug_errors.append(f"google.generativeai {model_name}: {exc}")
                continue
        if (
            os.getenv("GEMINI_DEBUG", "").lower() in {"1", "true", "yes"}
            and debug_errors
        ):
            return "[AI model not available] " + " | ".join(debug_errors[:2])
        return None
    except Exception as exc:
        if os.getenv("GEMINI_DEBUG", "").lower() in {"1", "true", "yes"}:
            return f"[AI model not available] google.generativeai import/init: {exc}"
        return None


def generate_ai_reply(prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "[AI model not available]"

    text = _generate_with_google_genai(prompt, api_key)
    if text:
        return text

    text = _generate_with_google_generativeai(prompt, api_key)
    if text:
        return text

    return "[AI model not available]"


def handle_webchat_message(_, message):
    user_lang = detect_language(message)
    prompt = (
        "You are a helpful AI assistant for a business. "
        f"Respond in the user's language: {user_lang}. User says: {message}"
    )
    ai_reply = generate_ai_reply(prompt)
    if user_lang != "en":
        ai_reply = translate_text(ai_reply, user_lang)
    return ai_reply

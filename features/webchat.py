from google import genai
from features.multilang import detect_language, translate_text
import os
from dotenv import load_dotenv

load_dotenv()
# --- Google Generative AI compatibility guard ---
try:
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
except Exception:
    client = None


def handle_webchat_message(_, message):
    user_lang = detect_language(message)
    prompt = f"You are a helpful AI assistant for a Roofing company. Respond in the user's language: {user_lang}. User says: {message}"
    if client:
        response = client.models.generate_content(
            model="gemini-1.5-flash", contents=prompt
        )
        ai_reply = response.text
    else:
        ai_reply = "[AI model not available]"
    if user_lang != "en":
        ai_reply = translate_text(ai_reply, user_lang)
    return ai_reply

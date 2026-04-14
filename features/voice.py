import os
import base64
import json
from datetime import UTC, datetime

from dotenv import load_dotenv

load_dotenv()


def get_audio_transcript(audio_data: bytes, format: str = "wav") -> str | None:
    if not audio_data:
        return None

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        from google import genai as google_genai

        client = google_genai.Client(api_key=api_key)

        mime_type = f"audio/{format}" if format != "webm" else "audio/webm"

        try:
            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=[
                    {
                        "mime_type": mime_type,
                        "data": base64.b64encode(audio_data).decode("utf-8"),
                    },
                    "Transcribe this audio to text. Only output the transcribed text.",
                ],
            )
            if response and response.text:
                return response.text.strip()
        except Exception:
            pass

    except Exception as e:
        print(f"[Voice] Audio transcription error: {e}")

    return None


def text_to_speech(text: str, language: str = "en") -> bytes | None:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    try:
        from google import genai as google_genai

        client = google_genai.Client(api_key=api_key)

        response = client.models.generate_content(
            model="gemini-2.0-flash-exp-0820",
            contents=[f"Generate a short audio response in {language} for: {text}"],
            config={
                "response_modalities": ["audio"],
            },
        )

        if response and hasattr(response, "inline_data"):
            return response.inline_data.data

    except Exception as e:
        print(f"[Voice] TTS generation error: {e}")

    return None


def handle_voice_call(audio_data: bytes, format: str = "wav") -> dict:
    transcript = get_audio_transcript(audio_data, format)

    if not transcript:
        return {
            "transcript": None,
            "reply_text": "Sorry, I could not understand the audio.",
            "reply_audio": None,
        }

    prompt = (
        f"You are a helpful AI assistant for a Roofing company. User said: {transcript}"
    )

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    reply_text = None

    if api_key:
        try:
            from google import genai as google_genai

            client = google_genai.Client(api_key=api_key)
            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
            )
            if response and response.text:
                reply_text = response.text.strip()
        except Exception as e:
            print(f"[Voice] AI reply error: {e}")

    if not reply_text:
        reply_text = "Thank you for your call. We'll get back to you shortly."

    reply_audio = text_to_speech(reply_text)

    return {
        "transcript": transcript,
        "reply_text": reply_text,
        "reply_audio": base64.b64encode(reply_audio).decode("utf-8")
        if reply_audio
        else None,
    }

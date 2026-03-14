"""
Main module for Apex Roofing AI Booking Leads FastAPI app.
"""

import os
import json
import sqlite3
import typing_extensions as typing
from fastapi import FastAPI, Form, Response
from dotenv import load_dotenv
import google.genai as genai  # <-- FIXED import
from twilio.twiml.messaging_response import MessagingResponse

# Load environment variables
load_dotenv()

app = FastAPI()


# ==========================================
# 1. DATABASE SETUP (SQLite)
# ==========================================
conn = sqlite3.connect("leads.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute(
    """
    CREATE TABLE IF NOT EXISTS leads (
        phone TEXT PRIMARY KEY,
        name TEXT,
        zip_code TEXT,
        detail TEXT,
        qualified BOOLEAN
    )
"""
)
conn.commit()


def save_lead_to_db(phone, lead_data):
    """
    Save or update a lead in the database (generic fields).
    """
    # Add 'detail' column if not exists
    try:
        cursor.execute("ALTER TABLE leads ADD COLUMN detail TEXT")
    except sqlite3.OperationalError:
        pass  # Already exists
    cursor.execute(
        """
        INSERT OR REPLACE INTO leads (phone, name, zip_code, detail, qualified)
        VALUES (?, ?, ?, ?, ?)
    """,
        (
            phone,
            lead_data.get("name", ""),
            lead_data.get("zip_code", ""),
            lead_data.get("detail", ""),
            lead_data.get("is_qualified", False),
        ),
    )
    conn.commit()
    print(f"Lead {phone} saved to database: {lead_data}")


# ==========================================
# 2. GEMINI AI CHAT SETUP (Generic)
# ==========================================
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Load product/service config from environment or fallback to generic
PRODUCT_NAME = os.getenv("PRODUCT_NAME", "our product or service")
QUALIFY_QUESTIONS = os.getenv(
    "QUALIFY_QUESTIONS", "name, zip code, and a relevant detail"
).split(",")
BOOKING_LINK = os.getenv("BOOKING_LINK", "https://calendly.com/your-username/booking")
VIRTUAL_RECEPTIONIST_NAME = os.getenv("RECEPTIONIST_NAME", "Alex")

SYSTEM_INSTRUCTION = f"""
You are {VIRTUAL_RECEPTIONIST_NAME}, the virtual receptionist for a business.
Your goal is to qualify leads and get them to book a call, appointment, or demo for {PRODUCT_NAME}.
Rule 1: Be conversational and brief (SMS style).
Rule 2: Ask ONLY ONE question at a time.
Rule 3: You must find out: {', '.join(QUALIFY_QUESTIONS)}.
Rule 4: ONLY ONCE you have all required info, tell them they qualify and give them this exact link: {BOOKING_LINK}
"""

model = genai.GenerativeModel(
    model_name="gemini-1.5-flash", system_instruction=SYSTEM_INSTRUCTION
)

# Temporary memory mapping phone numbers to Chat objects
user_chats = {}


# ==========================================
# 3. STRUCTURED DATA EXTRACTION
# ==========================================


# Generic lead data structure
class LeadData(typing.TypedDict, total=False):
    name: str
    zip_code: str
    detail: str
    is_qualified: bool


def extract_lead_data(chat_history_text):
    """
    Extract structured lead data from chat history using Gemini.
    """
    extraction_model = genai.GenerativeModel(
        model_name="gemini-1.5-flash",
        generation_config={
            "response_mime_type": "application/json",
            "response_schema": LeadData,
            "temperature": 0.1,
        },
    )
    prompt = (
        f"Extract the lead's name, zip code, and a relevant detail from this conversation for {PRODUCT_NAME}. "
        "If not provided yet, leave blank. "
        "If all required info is provided, set is_qualified to true. "
        "Output as JSON with keys: name, zip_code, detail, is_qualified. "
        f"Conversation: {chat_history_text}"
    )
    result = extraction_model.generate_content(prompt)
    try:
        clean_data = json.loads(result.text)
    except json.JSONDecodeError as e:
        print(f"JSON decode error: {e}")
        clean_data = {
            "name": "",
            "zip_code": "",
            "detail": "",
            "is_qualified": False,
        }
    return clean_data


# ==========================================
# 4. THE TWILIO WEBHOOK ENDPOINT
# ==========================================
@app.post("/sms")
async def sms_reply(From: str = Form(...), Body: str = Form(...)):
    """
    Handle incoming SMS webhook from Twilio, interact with Gemini, and save lead data.
    """
    try:
        # 1. Get or start the chat session for this phone number
        chat_session = user_chats.get(From)
        if not chat_session:
            chat_session = model.start_chat(history=[])
            user_chats[From] = chat_session

        # 2. Send the incoming text to Gemini
        response = chat_session.send_message(Body)

        # 3. Prepare the Twilio XML response
        resp = MessagingResponse()
        resp.message(response.text)

        # 4. BACKGROUND TASK: Extract data and save to DB
        chat_history = str(chat_session.history)
        extracted_json = extract_lead_data(chat_history)
        save_lead_to_db(From, extracted_json)

        # 5. Send the reply back to the lead
        return Response(content=str(resp), media_type="application/xml")

    except (KeyError, AttributeError, sqlite3.DatabaseError, RuntimeError) as e:
        print(f"System Error: {e}")
        return Response(content="System Error", status_code=500)

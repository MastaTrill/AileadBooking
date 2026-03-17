import asyncio
import os
import random
from playwright.async_api import async_playwright
from google import genai
from features.multilang import detect_language, translate_text
from dotenv import load_dotenv
from alerts import send_alert

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def get_ai_reply(user_text):
    user_lang = detect_language(user_text)
    prompt = f"You are a helpful assistant for a Roofing company. Be concise and professional. Respond in the user's language: {user_lang}. Lead says: {user_text}"
    response = client.models.generate_content(model="gemini-1.5-flash", contents=prompt)
    ai_reply = response.text
    if user_lang != "en":
        ai_reply = translate_text(ai_reply, user_lang)
    return ai_reply


async def run_bot():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(storage_state="auth.json")
        page = await context.new_page()
        await page.goto("https://messages.google.com/web/")
        print("🚀 Bot is live and watching for messages...")
        while True:
            try:
                unread_selector = ".unread"
                unread_chat = await page.query_selector(unread_selector)
                if unread_chat:
                    await unread_chat.click()
                    await asyncio.sleep(2)
                    messages = await page.query_selector_all(".message-text")
                    if messages:
                        last_msg = await messages[-1].inner_text()
                        print(f"📩 New Message: {last_msg}")
                        ai_reply = get_ai_reply(last_msg)
                        input_field = 'textarea[placeholder="Text message"]'
                        if ai_reply is not None:
                            await page.type(
                                input_field,
                                str(ai_reply),
                                delay=random.randint(50, 150),
                            )
                            await page.keyboard.press("Enter")
                            print(f"✅ AI Replied: {ai_reply}")
                        else:
                            print("⚠️ AI reply was None, skipping reply.")
                await asyncio.sleep(random.randint(10, 20))
            except Exception as e:
                send_alert(f"Watcher error: {str(e)}")
                await asyncio.sleep(30)


# To run: asyncio.run(run_bot())

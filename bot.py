import os
import asyncio
import threading
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateStatusRequest
from flask import Flask

API_ID = int(os.environ.get("API_ID"))
API_HASH = os.environ.get("API_HASH")
SESSION = os.environ.get("SESSION")

app = Flask(__name__)

@app.route('/')
def home():
    return "انا Online ✅"

async def telegram_main():
    client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)
    await client.start()
    me = await client.get_me()
    print(f"متصل: {me.first_name}")
    while True:
        await client(UpdateStatusRequest(offline=False))
        print("انا Online")
        await asyncio.sleep(180)

def run_telegram():
    asyncio.run(telegram_main())

if __name__ == "__main__":
    # شغل التليجرام في الخلفية
    threading.Thread(target=run_telegram, daemon=True).start()
    # شغل السيرفر الوهمي عشان Render المجاني يرضى
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

import os
import asyncio
import threading
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateStatusRequest
from flask import Flask

API_ID = int(os.environ.get("API_ID"))
API_HASH = os.environ.get("API_HASH")
SESSION = os.environ.get("SESSION")

app = Flask(__name__)

@app.route('/')
def home():
    return "انا Online"

# عشان ميردش على نفس الشخص كل شوية ورا بعض
last_reply = {}

async def telegram_main():
    client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)
    await client.start()
    me = await client.get_me()
    print(f"متصل: {me.first_name}")

    # حلقة الـ Online
    async def keep_online():
        while True:
            try:
                await client(UpdateStatusRequest(offline=False))
            except:
                pass
            await asyncio.sleep(30)

    asyncio.create_task(keep_online())

    # لما حد يبعتلك رسالة
    @client.on(events.NewMessage(incoming=True))
    async def handler(event):
        # لو الرسالة منك انت، متردش
        if event.out:
            return
        # عايزين برايفت بس، مش جروبات
        if not event.is_private:
            return

        sender_id = event.sender_id
        now = asyncio.get_event_loop().time()

        # لو لسه رادد عليه من أقل من 5 دقايق، اعمل typing بس من غير ما ترد تاني عشان ميبانش سبام
        if sender_id in last_reply and now - last_reply[sender_id] < 300:
            async with client.action(event.chat_id, 'typing'):
                await asyncio.sleep(4)
            return

        last_reply[sender_id] = now

        # 1. يبان انك بتكتب
        async with client.action(event.chat_id, 'typing'):
            await asyncio.sleep(4)  # 4 ثواني كتابة

        # 2. بعدها ابعت الرد التلقائي
        await event.reply("سيب رسالتك و لما اشوفها هرد عليك 🤍💯")

    print("بوت الرد التلقائي شغال")
    await client.run_until_disconnected()

def run_telegram():
    asyncio.run(telegram_main())

if __name__ == "__main__":
    threading.Thread(target=run_telegram, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

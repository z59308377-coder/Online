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

last_reply = {}

async def telegram_main():
    client = TelegramClient(StringSession(SESSION), API_ID, API_HASH)
    await client.start()
    me = await client.get_me()
    print(f"متصل: {me.first_name}")

    async def keep_online():
        while True:
            try:
                await client(UpdateStatusRequest(offline=False))
            except:
                pass
            await asyncio.sleep(30)

    asyncio.create_task(keep_online())

    @client.on(events.NewMessage(incoming=True))
    async def handler(event):
        if event.out:
            return
        if not event.is_private:
            return

        try:
            chat = await event.get_input_chat()
        except:
            return

        sender_id = event.sender_id
        now = asyncio.get_event_loop().time()

        if sender_id in last_reply and now - last_reply[sender_id] < 300:
            async with client.action(chat, 'typing'):
                await asyncio.sleep(4)
            return

        last_reply[sender_id] = now

        async with client.action(chat, 'typing'):
            await asyncio.sleep(4)

        await event.reply("سيب رسالتك و لما اشوفها هرد عليك 🤍💯")

    print("بوت الرد التلقائي شغال")
    await client.run_until_disconnected()

def run_telegram():
    asyncio.run(telegram_main())

if __name__ == "__main__":
    threading.Thread(target=run_telegram, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

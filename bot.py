import os
import asyncio
import threading
from datetime import datetime
from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateStatusRequest
from telethon.tl.functions.messages import SendReactionRequest
from telethon.tl.types import ReactionEmoji
from flask import Flask
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

API_ID = int(os.environ.get("API_ID"))
API_HASH = os.environ.get("API_HASH")
SESSION = os.environ.get("SESSION")
SECRETARY_TOKEN = os.environ.get("SECRETARY_BOT_TOKEN")
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))

app = Flask(__name__)

@app.route('/')
def home():
    return "انا Online"

# كل شخص ليه ليست رسايل لوحده
users_db = {}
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
            except Exception:
                pass
            await asyncio.sleep(30)

    asyncio.create_task(keep_online())

    @client.on(events.NewMessage(incoming=True))
    async def handler(event):
        if event.out:
            return
        if not event.is_private:
            return
        if event.message.action is not None:
            return

        sender = await event.get_sender()
        if sender is None or sender.bot:
            return
        if sender.id == 777000:
            return

        now = datetime.now()
        time_str = now.strftime("%Y-%m-%d %H:%M:%S")
        uid = sender.id
        if uid not in users_db:
            users_db[uid] = {
                "name": sender.first_name or "بدون اسم",
                "username": f"@{sender.username}" if sender.username else "مفيش يوزر",
                "user_id": uid,
                "messages": []
            }
        users_db[uid]["messages"].append({
            "text": event.raw_text or "(رسالة مش نص)",
            "time": time_str,
            "read": False
        })
        # خلي اخر 20 رسالة بس لكل واحد
        if len(users_db[uid]["messages"]) > 20:
            users_db[uid]["messages"].pop(0)

        try:
            chat = await event.get_input_chat()
        except Exception:
            return

        try:
            await client(SendReactionRequest(
                peer=chat,
                msg_id=event.message.id,
                reaction=[ReactionEmoji(emoticon='⚡')],
                big=True
            ))
            print("عملت ريأكشن ⚡ تمام")
        except Exception as e:
            print(f"مشكلة في الريأكشن: {e}")

        sender_id = event.sender_id
        loop_time = asyncio.get_event_loop().time()
        if sender_id in last_reply and loop_time - last_reply[sender_id] < 300:
            async with client.action(chat, 'typing'):
                await asyncio.sleep(4)
            return

        last_reply[sender_id] = loop_time
        async with client.action(chat, 'typing'):
            await asyncio.sleep(4)

        await event.reply("<b>أنا مشغول شوية دلوقتي،\n\nبس رسالتك في مكانها وهرد عليك. 🪐🤖</b>", parse_mode='html')

    await client.run_until_disconnected()

def run_telegram():
    asyncio.run(telegram_main())

async def start_secretary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return
    keyboard = [[InlineKeyboardButton("📩 الرسايل", callback_data="show_messages")]]
    await update.message.reply_text(
        "اهلا انا البوت سكرتير 🤖\nشوف الرسايل اللي جاتلك",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_badaa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return
    if update.message.text.strip() in ["بدء", "بدا", "/start"]:
        await start_secretary(update, context)

def get_users_keyboard():
    keyboard = []
    for uid, u in users_db.items():
        unread = sum(1 for m in u["messages"] if not m["read"])
        total = len(u["messages"])
        if unread > 0:
            label = f"👤 {u['name']} - {unread} غير مقروء / {total}"
        else:
            label = f"✅ {u['name']} - {total} مقروء"
        keyboard.append([InlineKeyboardButton(label, callback_data=f"user_{uid}_0")])
    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back")])
    return keyboard

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.from_user.id != OWNER_ID:
        return

    if query.data == "show_messages":
        if not users_db:
            await query.edit_message_text("لسه مفيش رسايل وصلت.")
            return
        await query.edit_message_text("اختار شخص:", reply_markup=InlineKeyboardMarkup(get_users_keyboard()))

    elif query.data.startswith("user_"):
        # user_{uid}_{index}
        parts = query.data.split("_")
        uid = int(parts[1])
        idx = int(parts[2])
        u = users_db.get(uid)
        if not u:
            await query.edit_message_text("الشخص ده مش موجود.")
            return
        msgs = u["messages"]
        if idx < 0:
            idx = 0
        if idx >= len(msgs):
            idx = len(msgs) - 1
        # اول ما تفتح الرسالة تبقى مقروءة
        msgs[idx]["read"] = True
        m = msgs[idx]
        unread = sum(1 for x in msgs if not x["read"])
        status = "🆕 غير مقروء" if not m["read"] else "✅ مقروء"
        # بس احنا لسه معلمينها مقروءة، فهنبين الحالة قبل التعليم؟ لا، هنبين انها بقت مقروءة
        text = (
            f"👤 من: {u['name']}\n"
            f"🔗 اليوزر: {u['username']}\n"
            f"🆔 الايدي: {u['user_id']}\n"
            f"📩 الرسالة {idx+1} من {len(msgs)} - {status}\n"
            f"🆕 لسه غير مقروء عندك: {unread}\n"
            f"🕐 الوقت: {m['time']}\n\n"
            f"💬 الرسالة:\n{m['text']}"
        )
        keyboard = []
        # زرار التقليب
        nav = []
        if idx > 0:
            nav.append(InlineKeyboardButton("◀️ اللي قبلها", callback_data=f"user_{uid}_{idx-1}"))
        if idx < len(msgs) - 1:
            nav.append(InlineKeyboardButton("اللي بعدها ▶️", callback_data=f"user_{uid}_{idx+1}"))
        if nav:
            keyboard.append(nav)
        # زرار الدخول على ملفه - زرار حقيقي مش رابط
        keyboard.append([InlineKeyboardButton("👤 افتح ملفه", url=f"tg://user?id={uid}")])
        keyboard.append([InlineKeyboardButton("🔙 لكل الأشخاص", callback_data="show_messages")])
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

    elif query.data == "back":
        keyboard = [[InlineKeyboardButton("📩 الرسايل", callback_data="show_messages")]]
        await query.edit_message_text(
            "اهلا انا البوت سكرتير 🤖\nشوف الرسايل اللي جاتلك",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

async def run_secretary():
    app_bot = ApplicationBuilder().token(SECRETARY_TOKEN).build()
    app_bot.add_handler(CommandHandler("start", start_secretary))
    app_bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_badaa))
    app_bot.add_handler(CallbackQueryHandler(button_handler))
    await app_bot.initialize()
    await app_bot.start()
    await app_bot.updater.start_polling(drop_pending_updates=True)
    while True:
        await asyncio.sleep(3600)

def run_secretary_thread():
    asyncio.run(run_secretary())

if __name__ == "__main__":
    threading.Thread(target=run_telegram, daemon=True).start()
    threading.Thread(target=run_secretary_thread, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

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

messages_db = []
last_reply = {}
waiting_for_id = False
deleted_messages = []
secretary_bot_instance = None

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
        messages_db.append({
            "msg_id": event.message.id,
            "name": sender.first_name or "بدون اسم",
            "username": f"@{sender.username}" if sender.username else "مفيش يوزر",
            "user_id": sender.id,
            "text": event.raw_text or "(رسالة مش نص)",
            "time": time_str,
            "read": False,
        })
        if len(messages_db) > 50:
            messages_db.pop(0)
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

    # 3 - اللي يمسح رسالته هنفضحه 😂
    @client.on(events.MessageDeleted)
    async def deleted_handler(event):
        for deleted_id in event.deleted_ids:
            for m in messages_db:
                if m.get("msg_id") == deleted_id:
                    text = f"👻 فضيحة!\n{m['name']} مسح الرسالة دي:\n\n💬 {m['text']}\n🕐 كانت الساعة: {m['time']}"
                    deleted_messages.append(text)
                    if secretary_bot_instance:
                        try:
                            await secretary_bot_instance.bot.send_message(chat_id=OWNER_ID, text=text)
                        except Exception:
                            pass
                    break

    # 5 - وضع الشبح 👻
    @client.on(events.UserUpdate)
    async def ghost_handler(event):
        try:
            user = await event.get_user()
            if user is None or user.bot or user.id == 777000:
                return
            name = user.first_name or "حد"
            if event.online:
                text = f"👻 {name} بقى اونلاين دلوقتي!"
                if secretary_bot_instance:
                    try:
                        await secretary_bot_instance.bot.send_message(chat_id=OWNER_ID, text=text)
                    except Exception:
                        pass
            if event.typing:
                text = f"✍️ {name} بيكتبلك دلوقتي..."
                if secretary_bot_instance:
                    try:
                        await secretary_bot_instance.bot.send_message(chat_id=OWNER_ID, text=text)
                    except Exception:
                        pass
        except Exception:
            pass

    await client.run_until_disconnected()

def run_telegram():
    asyncio.run(telegram_main())

async def start_secretary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != OWNER_ID:
        return
    keyboard = [
        [InlineKeyboardButton("📩 الرسايل", callback_data="show_messages")],
        [InlineKeyboardButton("👻 الرسايل اللي اتمسحت", callback_data="show_deleted")],
        [InlineKeyboardButton("👤 فتح ملف بالايدي", callback_data="ask_id")]
    ]
    await update.message.reply_text(
        "اهلا انا البوت سكرتير 🤖\nشوف الرسايل اللي جاتلك",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_badaa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global waiting_for_id
    if update.effective_user.id != OWNER_ID:
        return
    text = update.message.text.strip()
    if waiting_for_id and text.isdigit():
        waiting_for_id = False
        uid = text
        keyboard = [[InlineKeyboardButton("👤 افتح ملفه", url=f"tg://user?id={uid}")]]
        await update.message.reply_text(
            f"تمام، ده ملف الايدي {uid}:\nدوس على الزرار اللي تحت عشان تفتحه",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    if text in ["بدء", "بدا", "/start"]:
        await start_secretary(update, context)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global waiting_for_id
    query = update.callback_query
    await query.answer()
    if query.from_user.id != OWNER_ID:
        return

    if query.data == "show_messages":
        if not messages_db:
            await query.edit_message_text("لسه مفيش رسايل وصلت.")
            return
        keyboard = []
        for idx, m in enumerate(reversed(messages_db)):
            real_idx = len(messages_db) - 1 - idx
            if not m.get("read", False):
                label = f"🆕 {m['name']} - غير مقروء"
            else:
                label = f"✅ {m['name']} - مقروء"
            keyboard.append([
                InlineKeyboardButton(label, callback_data=f"msg_{real_idx}"),
                InlineKeyboardButton("ℹ️ معلوماته", callback_data=f"info_{real_idx}")
            ])
        keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back")])
        await query.edit_message_text("اختار رسالة:", reply_markup=InlineKeyboardMarkup(keyboard))

    elif query.data.startswith("msg_"):
        idx = int(query.data.split("_")[1])
        m = messages_db[idx]
        m["read"] = True
        unread = sum(1 for x in messages_db if not x.get("read", False))
        text = f"👤 من: {m['name']}\n🕐 الوقت: {m['time']}\n📩 الحالة: مقروء ✅\n🆕 لسه غير مقروء عندك: {unread}\n\n💬 الرسالة:\n{m['text']}"
        keyboard = []
        nav = []
        if idx > 0:
            nav.append(InlineKeyboardButton("◀️ اللي قبلها", callback_data=f"msg_{idx-1}"))
        if idx < len(messages_db) - 1:
            nav.append(InlineKeyboardButton("اللي بعدها ▶️", callback_data=f"msg_{idx+1}"))
        if nav:
            keyboard.append(nav)
        keyboard.append([InlineKeyboardButton("🔄 رجعها غير مقروء", callback_data=f"unread_{idx}")])
        keyboard.append([InlineKeyboardButton("🔙 للرسايل", callback_data="show_messages")])
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

    elif query.data.startswith("unread_"):
        idx = int(query.data.split("_")[1])
        messages_db[idx]["read"] = False
        await query.answer("رجعتها غير مقروء ✅")
        keyboard = []
        for i, mm in enumerate(reversed(messages_db)):
            real_idx = len(messages_db) - 1 - i
            if not mm.get("read", False):
                label = f"🆕 {mm['name']} - غير مقروء"
            else:
                label = f"✅ {mm['name']} - مقروء"
            keyboard.append([
                InlineKeyboardButton(label, callback_data=f"msg_{real_idx}"),
                InlineKeyboardButton("ℹ️ معلوماته", callback_data=f"info_{real_idx}")
            ])
        keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back")])
        await query.edit_message_text("اختار رسالة:", reply_markup=InlineKeyboardMarkup(keyboard))

    elif query.data.startswith("info_"):
        idx = int(query.data.split("_")[1])
        m = messages_db[idx]
        text = (
            f"👤 الاسم: {m['name']}\n"
            f"🔗 اليوزر: {m['username']}\n"
            f"🆔 الايدي: {m['user_id']}\n\n"
            f"📂 الرابط:\n"
            f"tg://user?id={m['user_id']}"
        )
        keyboard = [[InlineKeyboardButton("🔙 للرسايل", callback_data="show_messages")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

    elif query.data == "show_deleted":
        if not deleted_messages:
            await query.edit_message_text(
                "لسه محدش مسح حاجة 😂",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]])
            )
            return
        text = "\n\n---\n\n".join(deleted_messages[-5:])
        await query.edit_message_text(
            f"الرسايل اللي اتمسحت:\n\n{text}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]])
        )

    elif query.data == "ask_id":
        waiting_for_id = True
        await query.edit_message_text(
            "تمام، ارسل الID\nمثال: 7305720183",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]])
        )

    elif query.data == "back":
        keyboard = [
            [InlineKeyboardButton("📩 الرسايل", callback_data="show_messages")],
            [InlineKeyboardButton("👻 الرسايل اللي اتمسحت", callback_data="show_deleted")],
            [InlineKeyboardButton("👤 فتح ملف بالايدي", callback_data="ask_id")]
        ]
        await query.edit_message_text(
            "اهلا انا البوت سكرتير 🤖\nشوف الرسايل اللي جاتلك",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

async def run_secretary():
    global secretary_bot_instance
    app_bot = ApplicationBuilder().token(SECRETARY_TOKEN).build()
    secretary_bot_instance = app_bot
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

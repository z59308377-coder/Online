import os
import asyncio
import threading
import random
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
known_users = {}
conversations = {}

FOOTER = "\n\n---\n🤖 ده رد تلقائي، تم تطويره من حمزه"

def get_conversation_reply(user_id, text, name):
    t = text.lower().strip()
    # فتح كلام
    if t in [".", "..", "...", "....", ".....", "......", "؟", "؟؟", "؟؟؟", "؟؟؟؟", "!", "!!", "!!!", "ها", "هاا", "هاه", "مم", "امم", "اه", "اوه", "يو", "الو", "الوو", "hey", "hi", "hello"]:
        return random.choice([
            f"ها يا {name}؟ 😂 عايز تقول ايه؟",
            f"نعم؟ 😅 شكلك عايز تقول حاجة ومكسوف",
            f"ها؟ 👀 بتبعت نقط ليه، احكي",
            f"ايوة يا {name}، سامعك، قول عايز ايه؟",
            f"... وبعدين؟ 😂 كمل",
            f"شكلك عايز تفتح كلام ومش عارف تبدأ منين، ابدأ وانا سامعك",
            f"الووو، موجود اهو، قول 😂",
        ]) + FOOTER
    if user_id not in conversations:
        conversations[user_id] = {"stage": 0, "name": name}
    stage = conversations[user_id]["stage"]
    if any(x in t for x in ["باي", "سلام", "هقفل", "همشي", "مع السلامة", "تصبح", "هروح"]):
        conversations[user_id]["stage"] = 0
        return random.choice([f"ماشي يا {name}، خد بالك من نفسك، وحمزه هيرد عليك اول ما يفضى. 👋", f"ماشي، سلام يا {name}، متتأخرش عليا 😂", f"تمام، روح وارجعلي، مستنيك"]) + FOOTER
    # سلامات وتحيات
    if any(x in t for x in ["سلام", "هاي", "هلو", "اهلا", "ازيك", "عامل ايه", "اخبارك", "صباح", "مساء", "يومك", "جمعة", "رمضان", "عيد"]):
        conversations[user_id]["stage"] = 1
        return random.choice([f"اهلا يا {name}، عامل ايه؟ طمني عليك 🪐", f"اهلا اهلا، نورت يا {name}، عامل ايه؟", f"هلا والله، عامل ايه يا {name}؟", f"صباحك / مساءك فل يا {name}، عامل ايه؟ 🌞"]) + FOOTER
    if any(x in t for x in ["تمام", "الحمدلله", "كويس", "بخير", "زي الفل", "عال العال"]):
        conversations[user_id]["stage"] = 2
        return random.choice([f"الحمدلله انك بخير يا {name}، قولي بقى كنت عايز حمزه في ايه؟", f"دايما يارب يا {name}، ها كنت عايز ايه؟", f"تمام، احكيلي بقى عايز ايه؟"]) + FOOTER
    # حب ورومانسية
    if any(x in t for x in ["بحبك", "بحب", "وحشتني", "وحشني", "مشتاق", "عشق", "قلبي", "حبيبي", "حبيبتي", "عمري", "روحي"]):
        conversations[user_id]["stage"] = 1
        return random.choice([f"وانت كمان يا {name}، وحشتني والله ❤️ عامل ايه؟", f"ياااا، الكلام الحلو ده، وانت كمان يا {name} ❤️", f"قلبي يا ناس، {name} بيقول بحبك 😂❤️"]) + FOOTER
    # زعل وحزن
    if any(x in t for x in ["زعلان", "متضايق", "مخنوق", "تعبان", "مكتئب", "حزين", "عيط", "ببكي", "مش طايق", "زهقان", "ملل"]):
        conversations[user_id]["stage"] = 2
        return random.choice([f"مالك يا {name}؟ احكيلي، انا سامعك، وحمزه هيرد عليك اول ما يفضى. 🫂", f"ليه كده يا {name}؟ ايه اللي مزعلك؟ احكيلي", f"متزعلش يا {name}، كل حاجة هتبقى تمام، احكيلي مالك"]) + FOOTER
    # غضب وشتيمة
    if any(x in t for x in ["غبي", "اهبل", "زفت", "خنزير", "كلب", "حمار", "غور", "ابعد", "بكرهك", "مش طايقك", "قرف"]):
        return random.choice([f"ايه يا {name}؟ ليه كده؟ روق بس، احكيلي مالك 😅", f"خلاص خلاص، اهدى يا {name}، ايه اللي حصل؟", f"لا لا، متتعصبش يا {name}، احكيلي مالك"]) + FOOTER
    # هزار وضحك
    if any(x in t for x in ["😂", "ههه", "ضحك", "بتضحك", "مضحك", "فصلتني", "هموت"]):
        return random.choice([f"😂😂 بتضحك على ايه، احكيلي", f"😂😂 فصلتني يا {name}، كمل", f"ههههه، انت مسخرة يا {name} 😂"]) + FOOTER
    # شكر
    if any(x in t for x in ["شكرا", "تسلم", "ميرسي", "متشكر", "كتر خيرك"]):
        conversations[user_id]["stage"] = 0
        return random.choice([f"العفو يا {name}، اي وقت 🤍", f"حبيبي يا {name}، ده واجبي 😂", f"العفو، انت تأمر يا {name}"]) + FOOTER
    # فلوس وشغل ومصلحة
    if any(x in t for x in ["فلوس", "شغل", "مصلحة", "عايز", "محتاج", "وظيفة", "راتب", "دين", "سلف"]):
        conversations[user_id]["stage"] = 2
        return random.choice([f"تمام يا {name}، فهمتك، احكيلي عايز ايه بالظبط في الشغل / الفلوس، وحمزه هيرد عليك. 💼", f"تمام، موضوع الفلوس / الشغل ده، احكيلي التفاصيل، وحمزه هيشوفه", f"ماشي يا {name}، قولي محتاج ايه؟"]) + FOOTER
    # دراسة وامتحانات
    if any(x in t for x in ["مذاكرة", "امتحان", "دراسة", "كلية", "مدرسة", "نجحت", "سقطت", "درجات"]):
        return random.choice([f"ربنا معاك يا {name} في الدراسة، عملت ايه؟ 📚", f"الدراسة عاملة معاك ايه يا {name}؟", f"شد حيلك يا {name}، هتنجح ان شاء الله 💪"]) + FOOTER
    # اكل
    if any(x in t for x in ["اكل", "جعان", "عطشان", "فطار", "غدا", "عشا", "اكل ايه"]):
        return random.choice([f"جعان يا {name}؟ 😂 روح كل، انا كمان جعان", f"اكل ايه النهاردة يا {name}؟", f"ياعم كل، الاكل اهم حاجة 😂"]) + FOOTER
    # نوم
    if any(x in t for x in ["نوم", "نعسان", "هنام", "صحيت", "ارق", "سهران"]):
        return random.choice([f"نام يا {name}، انت سهران ليه؟ 😴", f"تصبح على خير يا {name}، نام بدري", f"سهران ليه يا {name}؟ مش بتنام بدري ليه؟"]) + FOOTER
    # سفر وخروج
    if any(x in t for x in ["سفر", "خروج", "فسحة", "مصيف", "رحلة", "نخرج", "نتقابل"]):
        return random.choice([f"يالا نخرج يا {name}؟ 😂 فين؟", f"سفر؟ فين يا {name}؟ خدني معاك 😂", f"نتقابل امتى يا {name}؟"]) + FOOTER
    # كورة والعاب
    if any(x in t for x in ["كورة", "اهلي", "زمالك", "ماتش", "لعبة", "ببجي", "فري فاير", "بلايستيشن", "جيم"]):
        return random.choice([f"ايه يا {name}، بتلعب ايه؟ ⚽", f"الكورة عاملة معاك ايه يا {name}؟", f"يالا نلعب يا {name}، انت جاهز؟ 🎮"]) + FOOTER
    # دين
    if any(x in t for x in ["صلاة", "ربنا", "دعاء", "استغفر", "الحمدلله", "ان شاء الله", "ماشاء الله"]):
        return random.choice([f"ربنا يكرمك يا {name} 🤲", f"ان شاء الله خير يا {name}، ربنا معاك", f"ماشاء الله يا {name}، ربنا يباركلك"]) + FOOTER
    # سؤال عام
    if "؟" in t or "?" in t or any(x in t for x in ["ليه", "ازاي", "امتى", "فين", "مين", "ايه", "هل"]):
        conversations[user_id]["stage"] = 3
        return random.choice([f"سؤال حلو يا {name}، انا سجلته وحمزه هيرد عليك فيه. فيه حاجة تانية؟", f"تمام يا {name}، فهمت سؤالك، حمزه هيرد عليك فيه اول ما يفضى", f"سؤالك وصل يا {name}، استنى حمزه هيرد عليك"]) + FOOTER
    # فينك
    if any(x in t for x in ["فينك", "انت فين", "مختفي", "مش بترد", "مبتردش", "مبترد"]):
        return random.choice([f"انا موجود اهو يا {name}، بس مشغول شوية وهرد عليك. 🪐", f"موجود يا {name}، متقلقش، هرد عليك", f"انا هنا يا {name}، بس حمزه مشغول شوية"]) + FOOTER
    # صور وفيديو
    if any(x in t for x in ["صورة", "فيديو", "ابعت", "وريني", "صوت", "ريكورد"]):
        return random.choice([f"تمام يا {name}، ابعت وانا هشوفها اول ما افضى. 📸", f"ابعت يا {name}، مستنيك", f"وريني يا {name}، ابعت"]) + FOOTER
    # مراحل المحادثة العامة
    if stage == 1:
        conversations[user_id]["stage"] = 2
        return f"تمام يا {name}، فهمتك، كمل، انا سامعك، وحمزه هيرد عليك اول ما يفضى. 👂" + FOOTER
    if stage == 2:
        conversations[user_id]["stage"] = 3
        return f"تمام يا {name}، انا سجلت كلامك كله وحمزه هيشوفه. عايز تقول حاجة تانية؟" + FOOTER
    if stage == 3:
        if any(x in t for x in ["لا", "مفيش", "خلاص", "بس كده"]):
            conversations[user_id]["stage"] = 0
            return f"تمام يا {name}، رسالتك وصلت كلها لحمزه، وهيرد عليك اول ما يفضى. 🤍" + FOOTER
        return f"تمام يا {name}، كمل انا سامعك، وكل كلامك بيوصل لحمزه. 👂" + FOOTER
    return random.choice([f"تمام يا {name}، رسالتك وصلت، وحمزه هيرد عليك. 🪐", f"فهمتك يا {name}، كمل", f"تمام، انا سامعك يا {name}، قول كمان"]) + FOOTER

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
        if event.out: return
        if not event.is_private: return
        if event.message.action is not None: return
        sender = await event.get_sender()
        if sender is None or sender.bot: return
        if sender.id == 777000: return
        now = datetime.now()
        time_str = now.strftime("%Y-%m-%d %H:%M:%S")
        messages_db.append({"msg_id": event.message.id, "name": sender.first_name or "بدون اسم", "username": f"@{sender.username}" if sender.username else "مفيش يوزر", "user_id": sender.id, "text": event.raw_text or "(رسالة مش نص)", "time": time_str, "read": False})
        if len(messages_db) > 50:
            messages_db.pop(0)
        try:
            chat = await event.get_input_chat()
        except Exception:
            return
        try:
            await client(SendReactionRequest(peer=chat, msg_id=event.message.id, reaction=[ReactionEmoji(emoticon='⚡')], big=True))
        except Exception as e:
            print(f"مشكلة في الريأكشن: {e}")
        sender_id = event.sender_id
        loop_time = asyncio.get_event_loop().time()
        if sender_id in last_reply and loop_time - last_reply[sender_id] < 30:
            async with client.action(chat, 'typing'):
                await asyncio.sleep(3)
            return
        last_reply[sender_id] = loop_time
        async with client.action(chat, 'typing'):
            await asyncio.sleep(4)
        reply_text = get_conversation_reply(sender_id, event.raw_text or "", sender.first_name or "صاحبي")
        await event.reply(f"<b>{reply_text}</b>", parse_mode='html')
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
    @client.on(events.UserUpdate)
    async def ghost_handler(event):
        try:
            user = await event.get_user()
            if user is None or user.bot or user.id == 777000:
                return
            uid = user.id
            name = user.first_name or "بدون اسم"
            username = f"@{user.username}" if user.username else "مفيش يوزر"
            bio = getattr(user, 'about', '') or ""
            if uid not in known_users:
                known_users[uid] = {"name": name, "username": username, "bio": bio, "photo_id": getattr(user.photo, 'photo_id', None) if user.photo else None}
                return
            old = known_users[uid]
            if old["name"] != name:
                text = f"🕵️ فضيحة!\n{name} غير اسمه!\nمن: {old['name']}\nإلى: {name}"
                if secretary_bot_instance:
                    try:
                        await secretary_bot_instance.bot.send_message(chat_id=OWNER_ID, text=text)
                    except Exception:
                        pass
                old["name"] = name
            if old["username"] != username:
                text = f"🕵️ فضيحة!\n{name} غير يوزره!\nمن: {old['username']}\nإلى: {username}"
                if secretary_bot_instance:
                    try:
                        await secretary_bot_instance.bot.send_message(chat_id=OWNER_ID, text=text)
                    except Exception:
                        pass
                old["username"] = username
            if old["bio"] != bio:
                text = f"🕵️ فضيحة!\n{name} غير الـ Bio بتاعه!\nالقديم: {old['bio'] or 'مفيش'}\nالجديد: {bio or 'مفيش'}"
                if secretary_bot_instance:
                    try:
                        await secretary_bot_instance.bot.send_message(chat_id=OWNER_ID, text=text)
                    except Exception:
                        pass
                old["bio"] = bio
            new_photo_id = getattr(user.photo, 'photo_id', None) if user.photo else None
            if old["photo_id"] != new_photo_id:
                text = f"🕵️ فضيحة!\n{name} غير صورته! 📸\nروح شوف صورته الجديدة"
                if secretary_bot_instance:
                    try:
                        await secretary_bot_instance.bot.send_message(chat_id=OWNER_ID, text=text)
                    except Exception:
                        pass
                old["photo_id"] = new_photo_id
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
    if update.effective_user.id != OWNER_ID: return
    keyboard = [
        [InlineKeyboardButton("📩 الرسايل", callback_data="show_messages")],
        [InlineKeyboardButton("👻 الرسايل اللي اتمسحت", callback_data="show_deleted")],
        [InlineKeyboardButton("👤 فتح ملف بالايدي", callback_data="ask_id")]
    ]
    await update.message.reply_text("اهلا انا البوت سكرتير 🤖\nشوف الرسايل اللي جاتلك", reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_badaa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global waiting_for_id
    if update.effective_user.id != OWNER_ID: return
    text = update.message.text.strip()
    if waiting_for_id and text.isdigit():
        waiting_for_id = False
        uid = text
        keyboard = [[InlineKeyboardButton("👤 افتح ملفه", url=f"tg://user?id={uid}")]]
        await update.message.reply_text(f"تمام، ده ملف الايدي {uid}:\nدوس على الزرار اللي تحت عشان تفتحه", reply_markup=InlineKeyboardMarkup(keyboard))
        return
    if text in ["بدء", "بدا", "/start"]:
        await start_secretary(update, context)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global waiting_for_id
    query = update.callback_query
    await query.answer()
    if query.from_user.id != OWNER_ID: return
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
            keyboard.append([InlineKeyboardButton(label, callback_data=f"msg_{real_idx}"), InlineKeyboardButton("ℹ️ معلوماته", callback_data=f"info_{real_idx}")])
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
            keyboard.append([InlineKeyboardButton(label, callback_data=f"msg_{real_idx}"), InlineKeyboardButton("ℹ️ معلوماته", callback_data=f"info_{real_idx}")])
        keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="back")])
        await query.edit_message_text("اختار رسالة:", reply_markup=InlineKeyboardMarkup(keyboard))
    elif query.data.startswith("info_"):
        idx = int(query.data.split("_")[1])
        m = messages_db[idx]
        text = f"👤 الاسم: {m['name']}\n🔗 اليوزر: {m['username']}\n🆔 الايدي: {m['user_id']}\n\n📂 الرابط:\ntg://user?id={m['user_id']}"
        keyboard = [[InlineKeyboardButton("🔙 للرسايل", callback_data="show_messages")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    elif query.data == "show_deleted":
        if not deleted_messages:
            await query.edit_message_text("لسه محدش مسح حاجة 😂", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]]))
            return
        text = "\n\n---\n\n".join(deleted_messages[-5:])
        await query.edit_message_text(f"الرسايل اللي اتمسحت:\n\n{text}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]]))
    elif query.data == "ask_id":
        waiting_for_id = True
        await query.edit_message_text("تمام، ارسل الID\nمثال: 7305720183", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="back")]]))
    elif query.data == "back":
        keyboard = [
            [InlineKeyboardButton("📩 الرسايل", callback_data="show_messages")],
            [InlineKeyboardButton("👻 الرسايل اللي اتمسحت", callback_data="show_deleted")],
            [InlineKeyboardButton("👤 فتح ملف بالايدي", callback_data="ask_id")]
        ]
        await query.edit_message_text("اهلا انا البوت سكرتير 🤖\nشوف الرسايل اللي جاتلك", reply_markup=InlineKeyboardMarkup(keyboard))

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

import os
import json
import asyncio
import logging
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.account import UpdateStatusRequest
from telegram import Update
from telegram.ext import (
    Application, MessageHandler, ContextTypes, filters
)

# ================== الإعدادات الأساسية فقط ==================
BOT_TOKEN = "8272038624:AAHfbYAOlU-vzvjzKv2mZG6KEwBzM6vMVkk"  # ⚠️ غيّره
OWNER_ID  = 7305720183

CONFIG_FILE = "config.json"   # لحفظ API_ID / API_HASH / SESSION

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

user_client = None
keep_online_task = None
CFG = {}  # الإعدادات المحفوظة


# ================== حفظ / تحميل الإعدادات ==================
def load_cfg():
    global CFG
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                CFG = json.load(f)
        except Exception:
            CFG = {}
    return CFG


def save_cfg():
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(CFG, f)
    except Exception as e:
        log.warning(f"save_cfg: {e}")


# ================== Telethon client ==================
def build_client():
    global user_client
    api_id = CFG.get("api_id")
    api_hash = CFG.get("api_hash")
    session = CFG.get("session", "")
    if not api_id or not api_hash:
        user_client = None
        return None
    user_client = TelegramClient(StringSession(session), api_id, api_hash)
    return user_client


def owner_only(func):
    async def wrapper(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id != OWNER_ID:
            return
        return await func(update, ctx)
    return wrapper


async def _keep_online_loop():
    while True:
        try:
            await user_client(UpdateStatusRequest(offline=False))
        except Exception as e:
            log.warning(f"keep_online: {e}")
        await asyncio.sleep(60)


async def start_online():
    global keep_online_task
    if not user_client:
        return "❌ مفيش عميل. ابعت: api_id"
    await user_client.connect()
    if not await user_client.is_user_authorized():
        return "❌ مش مسجل. ابعت: تسجيل"
    if keep_online_task is None or keep_online_task.done():
        keep_online_task = asyncio.create_task(_keep_online_loop())
    return "✅ الحساب أونلاين 24/7"


# ================== المعالج الرئيسي ==================
@owner_only
async def handle_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    global user_client
    text = update.message.text.strip()
    low = text.lower()
    state = ctx.user_data.get("state")

    # ============ تدفق الإعداد الأول ============
    if state == "wait_api_id":
        if not text.isdigit():
            await update.message.reply_text("❌ api_id لازم أرقام. جرب تاني:")
            return
        CFG["api_id"] = int(text)
        save_cfg()
        ctx.user_data["state"] = "wait_api_hash"
        await update.message.reply_text("✅ api_id اتحفظ.\nابعت api_hash:")
        return

    if state == "wait_api_hash":
        CFG["api_hash"] = text
        save_cfg()
        build_client()
        ctx.user_data["state"] = None
        await update.message.reply_text(
            "✅ api_hash اتحفظ.\n"
            "دلوقتي ابعت: تسجيل"
        )
        return

    # ============ تدفق تسجيل الدخول ============
    if state == "wait_phone":
        ctx.user_data["phone"] = text
        try:
            await user_client.connect()
            await user_client.send_code_request(text)
            ctx.user_data["state"] = "wait_code"
            await update.message.reply_text("📩 ابعت كود التحقق:")
        except Exception as e:
            ctx.user_data["state"] = None
            await update.message.reply_text(f"⚠️ {e}")
        return

    if state == "wait_code":
        try:
            await user_client.sign_in(ctx.user_data["phone"], code=text)
            await _finish_login(update)
        except Exception as e:
            if "password" in str(e).lower() or "SessionPasswordNeeded" in str(e):
                ctx.user_data["state"] = "wait_2fa"
                await update.message.reply_text("🔐 باسورد 2FA:")
            else:
                await update.message.reply_text(f"⚠️ {e}")
        return

    if state == "wait_2fa":
        try:
            await user_client.sign_in(password=text)
            await _finish_login(update)
        except Exception as e:
            await update.message.reply_text(f"⚠️ {e}")
        return

    # ============ استقبال SESSION_STRING جاهز (لو ضاع الملف) ============
    if state == "wait_session":
        CFG["session"] = text
        save_cfg()
        build_client()
        ctx.user_data["state"] = None
        msg = await start_online()
        await update.message.reply_text("✅ Session اتحفظ.\n" + msg)
        return

    # ============ الأوامر النصية ============
    if low in ("api_id", "اعداد", "setup", "/setup"):
        if CFG.get("api_id") and CFG.get("api_hash"):
            await update.message.reply_text(
                f"✅ api_id: {CFG['api_id']}\n"
                f"✅ api_hash: {CFG['api_hash'][:6]}...\n"
                f"✅ session: {'موجود' if CFG.get('session') else 'مش موجود'}"
            )
        else:
            ctx.user_data["state"] = "wait_api_id"
            await update.message.reply_text(
                "📋 تمام، هنعمل الإعداد خطوة بخطوة.\n"
                "1️⃣ ابعت api_id (أرقام من my.telegram.org):"
            )
        return

    if low in ("تسجيل", "login", "/login"):
        if not CFG.get("api_id") or not CFG.get("api_hash"):
            await update.message.reply_text("❌ ابعت api_id الأول (اكتب: اعداد)")
            return
        if not user_client:
            build_client()
        ctx.user_data["state"] = "wait_phone"
        await update.message.reply_text("📱 ابعت رقمك بصيغة دولية (+20...):")
        return

    if low in ("session", "/session"):
        if CFG.get("session"):
            await update.message.reply_text(
                "🔑 SESSION_STRING:\n\n"
                f"`{CFG['session']}`\n\n"
                "احفظه في Render Env Vars عشان متحتاجهوش تاني.",
                parse_mode="Markdown"
            )
        else:
            ctx.user_data["state"] = "wait_session"
            await update.message.reply_text(
                "📥 ابعت SESSION_STRING اللي حفظته قبل كده:"
            )
        return

    if low in ("حالة", "status", "/status"):
        if not user_client:
            await update.message.reply_text("❌ مش معد. ابعت: اعداد")
            return
        try:
            ok = await user_client.is_user_authorized()
            if ok:
                me = await user_client.get_me()
                await update.message.reply_text(
                    f"✅ مسجل: {me.first_name}\n🆔 {me.id}\n"
                    f"🌐 أونلاين: {'نعم' if keep_online_task and not keep_online_task.done() else 'لا'}"
                )
            else:
                await update.message.reply_text("❌ مش مسجل. ابعت: تسجيل")
        except Exception as e:
            await update.message.reply_text(f"⚠️ {e}")
        return

    if low in ("اونلاين", "online", "/online"):
        msg = await start_online()
        await update.message.reply_text(msg)
        return

    if low in ("اوفلاين", "offline", "/offline"):
        global keep_online_task
        try:
            if keep_online_task:
                keep_online_task.cancel()
                keep_online_task = None
            await user_client(UpdateStatusRequest(offline=True))
            await update.message.reply_text("😴 أوفلاين")
        except Exception as e:
            await update.message.reply_text(f"⚠️ {e}")
        return

    if low in ("خروج", "logout", "/logout"):
        try:
            if keep_online_task:
                keep_online_task.cancel()
            await user_client.log_out()
            CFG["session"] = ""
            save_cfg()
            await update.message.reply_text("🗑️ تم مسح الجلسة")
        except Exception as e:
            await update.message.reply_text(f"⚠️ {e}")
        return

    if low.startswith(("ارسل ", "send ", "/send ")):
        parts = text.split(maxsplit=2)
        if len(parts) < 3:
            await update.message.reply_text("الصيغة: ارسل @username النص")
            return
        try:
            await user_client.send_message(parts[1], parts[2])
            await update.message.reply_text("✅ اتبعتت")
        except Exception as e:
            await update.message.reply_text(f"⚠️ {e}")
        return

    # ============ مساعدة ============
    await update.message.reply_text(
        "الأوامر:\n"
        "• اعداد — إعداد api_id + api_hash\n"
        "• تسجيل — تسجيل الدخول برقمك\n"
        "• session — عرض/استرجاع SESSION_STRING\n"
        "• حالة — حالة الحساب\n"
        "• اونلاين / اوفلاين\n"
        "• ارسل @user النص\n"
        "• خروج — مسح الجلسة"
    )


async def _finish_login(update: Update):
    """يحفظ الـ session ويبعتللك إياه"""
    CFG["session"] = user_client.session.save()
    save_cfg()
    await update.message.reply_text(
        "✅ تم تسجيل الدخول!\n\n"
        "🔑 SESSION_STRING (احفظه على Render Env Vars):\n\n"
        f"`{CFG['session']}`",
        parse_mode="Markdown"
    )
    msg = await start_online()
    await update.message.reply_text(msg)


# ================== تشغيل ==================
async def post_init(app: Application):
    load_cfg()
    build_client()
    if user_client:
        try:
            await user_client.connect()
            if await user_client.is_user_authorized():
                await start_online()
                await app.bot.send_message(
                    OWNER_ID, "🚀 البوت شغال + الحساب أونلاين (Session محفوظ)"
                )
            else:
                await app.bot.send_message(
                    OWNER_ID, "🚀 البوت شغال. ابعت: تسجيل"
                )
        except Exception as e:
            await app.bot.send_message(OWNER_ID, f"🚀 البوت شغال\n⚠️ {e}")
    else:
        await app.bot.send_message(
            OWNER_ID,
            "🚀 البوت شغال لأول مرة.\n"
            "ابعت: اعداد — وهنمشي خطوة بخطوة"
        )


def main():
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.COMMAND, handle_text))
    app.run_polling()


if __name__ == "__main__":
    main()

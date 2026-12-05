import os
import asyncio
import threading
import time
from flask import Flask, request, render_template_string, redirect
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.errors import SessionPasswordNeededError
from pymongo import MongoClient

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-please-123456")

# ==========================================
# إعداد قاعدة البيانات (MongoDB)
# ==========================================
MONGO_URL = os.environ.get("MONGO_URL", "")
db = None
collection = None

def init_db():
    global db, collection
    if MONGO_URL:
        try:
            client = MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)
            db = client["telegram_bot"]
            collection = db["sessions"]
            print("✅ DB Connected Successfully")
        except Exception as e:
            print("❌ Mongo error:", e)

# بنشغل الاتصال
init_db()

def save_data(data):
    if collection is not None:
        collection.update_one({"_id": "main"}, {"$set": data}, upsert=True)

def load_data():
    if collection is not None:
        return collection.find_one({"_id": "main"}) or {}
    return {}

# ==========================================
# الخلفية 24/7 (ماسكة الحساب أونلاين)
# ==========================================
active_client = None

def start_background():
    global active_client
    print("🚀 Background Thread Started...")
    time.sleep(5) # استنى السيرفر ياخد نفسه
    
    while True:
        try:
            # لو الداتا بيز فصلت، نحاول نوصلها تاني
            if collection is None:
                init_db()
                time.sleep(5)
                continue

            data = load_data()
            if data and data.get("is_active") and data.get("session_string"):
                api_id = data.get("api_id")
                api_hash = data.get("api_hash")
                session_str = data.get("session_string")
                
                # لو العميل مش موجود أو فصل، ننشئه من جديد
                if active_client is None or not active_client.is_connected():
                    if active_client is not None:
                        try: active_client.disconnect()
                        except: pass
                    
                    print("🔄 Trying to connect Telegram Client...")
                    active_client = TelegramClient(StringSession(session_str), api_id, api_hash)
                    active_client.connect()
                    print("✅ Telegram Client Connected!")
                
                # التأكد إنه شغال وبيستقبل
                if active_client.is_connected():
                    try:
                        active_client.loop.run_until_complete(active_client.catch_up())
                    except Exception as e:
                        pass
            else:
                # لو مفيش جلسة محفوظة، نقفل العميل
                if active_client is not None:
                    try: active_client.disconnect()
                    except: pass
                    active_client = None

        except Exception as e:
            print("❌ Background Error:", e)
            active_client = None
        
        time.sleep(20) # كل 20 ثانية بيطمن

# تشغيل الخلفية
threading.Thread(target=start_background, daemon=True).start()

# ==========================================
# صفحات الموقع (HTML)
# ==========================================
HTML_MAIN = """
<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="UTF-8"><title>ابق متصل 24/7</title>
<style>
body { font-family: 'Segoe UI'; background: linear-gradient(135deg, #0c0f1e 0%, #1a1f35 100%); display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; padding: 20px; }
.container { background: #1e243b; padding: 35px 30px; border-radius: 24px; width: 100%; max-width: 480px; color: #fff; border: 1px solid #2f3a6b; text-align:center;}
h2 { color: #5d9eff; }
input { width: 100%; padding: 14px; margin-bottom: 20px; border: 2px solid #2f3a6b; border-radius: 14px; background: #0f1322; color: #fff; font-size: 16px; text-align:left; box-sizing: border-box;}
button { width: 100%; padding: 16px; background: #5d9eff; color: #0c0f1e; border: none; border-radius: 14px; font-size: 18px; font-weight: bold; cursor: pointer; }
.error { color: #ff6b6b; background: #2a1520; padding: 15px; border-radius: 10px; margin-bottom: 20px; }
</style>
</head>
<body><div class="container">
<h2>⚡ ابقَ متصل 24/7</h2>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="POST" action="/send_code">
<input type="text" name="phone" placeholder="+201234567890" required>
<input type="number" name="api_id" placeholder="1234567" required>
<input type="text" name="api_hash" placeholder="a1b2c3d4e5f6..." required>
<button type="submit">🚀 إرسال الكود</button>
</form>
</div></body></html>
"""

HTML_CODE = """
<!DOCTYPE html><html dir="rtl" lang="ar"><head><meta charset="UTF-8"><title>كود التحقق</title>
<style>
body { font-family: 'Segoe UI'; background: linear-gradient(135deg, #0c0f1e 0%, #1a1f35 100%); display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; }
.container { background: #1e243b; padding: 35px; border-radius: 24px; max-width: 420px; text-align: center; color: #fff; border: 1px solid #2f3a6b; }
input { width: 100%; padding: 16px; margin: 20px 0; background: #0f1322; border: 2px solid #2f3a6b; color: #fff; border-radius: 14px; font-size: 24px; text-align: center; letter-spacing: 8px; box-sizing: border-box;}
button { width: 100%; padding: 16px; background: #5d9eff; color: #0c0f1e; border: none; border-radius: 14px; font-size: 18px; font-weight: bold; cursor: pointer; }
.error { color: #ff6b6b; margin: 10px 0; }
</style></head><body><div class="container">
<h3 style="color:#5d9eff;">📲 كود التحقق</h3>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="POST" action="/verify_code">
<input type="text" name="code" placeholder="12345" required autofocus>
<button type="submit">✅ تأكيد</button>
</form></div></body></html>
"""

HTML_2FA = """
<!DOCTYPE html><html dir="rtl" lang="ar"><head><meta charset="UTF-8"><title>كلمة السر</title>
<style>
body { font-family: 'Segoe UI'; background: linear-gradient(135deg, #0c0f1e 0%, #1a1f35 100%); display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; }
.container { background: #1e243b; padding: 35px; border-radius: 24px; max-width: 420px; text-align: center; color: #fff; border: 1px solid #2f3a6b; }
input { width: 100%; padding: 16px; margin: 20px 0; background: #0f1322; border: 2px solid #2f3a6b; color: #fff; border-radius: 14px; font-size: 18px; text-align: center; box-sizing: border-box;}
button { width: 100%; padding: 16px; background: #5d9eff; color: #0c0f1e; border: none; border-radius: 14px; font-size: 18px; font-weight: bold; cursor: pointer; }
.error { color: #ff6b6b; margin: 10px 0; }
</style></head><body><div class="container">
<h3 style="color:#5d9eff;">🔐 التحقق بخطوتين</h3>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="POST" action="/verify_2fa">
<input type="password" name="password" placeholder="كلمة السر" required autofocus>
<button type="submit">🚀 تنشيط</button>
</form></div></body></html>
"""

HTML_SUCCESS = """
<!DOCTYPE html><html dir="rtl" lang="ar"><head><meta charset="UTF-8"><title>تم بنجاح</title>
<style>
body { font-family: 'Segoe UI'; background: linear-gradient(135deg, #0c0f1e 0%, #1a1f35 100%); display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; padding: 20px; }
.container { background: #1e243b; padding: 35px; border-radius: 24px; max-width: 500px; text-align: center; color: #fff; border: 1px solid #2f3a6b; }
h2 { color: #5d9eff; } .green { color: #00c853; font-size: 18px; }
code { background: #151b30; padding: 12px; border-radius: 10px; display: block; direction: ltr; color: #5d9eff; border: 1px solid #2f3a6b; margin: 15px 0; word-break: break-all; text-align: left; font-size: 13px; }
</style></head><body><div class="container">
<h2>✅ تم بنجاح!</h2>
<p class="green">🟢 الحساب متصل الآن 24/7</p>
<p style="color: #b0c4ff; margin-top: 20px;">الحساب هيفضل أونلاين طول ما السيرفر شغال.</p>
<code>{{ base_url }}/keepalive</code>
</div></body></html>
"""

def make_client(api_id, api_hash):
    return TelegramClient(StringSession(), api_id, api_hash)

# ==========================================
# المسارات (Routes)
# ==========================================
@app.route("/")
def index():
    return render_template_string(HTML_MAIN)

@app.route("/send_code", methods=["POST"])
def send_code():
    phone = request.form.get("phone", "").strip()
    api_id = request.form.get("api_id", "").strip()
    api_hash = request.form.get("api_hash", "").strip()
    
    if not phone or not api_id or not api_hash:
        return render_template_string(HTML_MAIN, error="كل الحقول مطلوبة")
    try:
        api_id = int(api_id)
    except:
        return render_template_string(HTML_MAIN, error="API ID لازم يكون رقم")
    
    async def send():
        client = make_client(api_id, api_hash)
        await client.connect()
        result = await client.send_code_request(phone)
        session_string = client.session.save()
        await client.disconnect()
        return result.phone_code_hash, session_string
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        hash_code, session_str = loop.run_until_complete(send())
        loop.close()
    except Exception as e:
        return render_template_string(HTML_MAIN, error=f"خطأ: {str(e)}")
    
    data = {"phone": phone, "api_id": api_id, "api_hash": api_hash, "phone_code_hash": hash_code, "session_string": session_str, "is_active": False}
    save_data(data)
    return render_template_string(HTML_CODE)

@app.route("/verify_code", methods=["POST"])
def verify_code():
    code = request.form.get("code", "").strip()
    if not code:
        return render_template_string(HTML_CODE, error="الكود مطلوب")
    
    data = load_data()
    if not data or not data.get("phone"):
        return redirect("/")
        
    phone = data.get("phone")
    api_id = data.get("api_id")
    api_hash = data.get("api_hash")
    phone_code_hash = data.get("phone_code_hash")
    
    async def verify():
        client = TelegramClient(StringSession(data.get("session_string")), api_id, api_hash)
        await client.connect()
        try:
            await client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)
            session_string = client.session.save()
            await client.disconnect()
            return "ok", session_string
        except SessionPasswordNeededError:
            await client.disconnect()
            return "2fa", None
        except Exception as e:
            await client.disconnect()
            return f"error:{str(e)}", None
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        res, new_session = loop.run_until_complete(verify())
        loop.close()
    except Exception as e:
        return render_template_string(HTML_CODE, error=f"خطأ: {str(e)}")
    
    if res == "ok":
        data["session_string"] = new_session
        data["is_active"] = True
        save_data(data)
        return redirect("/success")
    elif res == "2fa":
        return render_template_string(HTML_2FA)
    elif res.startswith("error:"):
        return render_template_string(HTML_CODE, error=res[6:])
    return redirect("/")

@app.route("/verify_2fa", methods=["POST"])
def verify_2fa():
    password = request.form.get("password", "")
    if not password:
        return render_template_string(HTML_2FA, error="كلمة السر مطلوبة")
    
    data = load_data()
    if not data or not data.get("phone"):
        return redirect("/")
        
    api_id = data.get("api_id")
    api_hash = data.get("api_hash")
    
    async def verify():
        client = TelegramClient(StringSession(data.get("session_string")), api_id, api_hash)
        await client.connect()
        try:
            await client.sign_in(password=password)
            session_string = client.session.save()
            await client.disconnect()
            return "ok", session_string
        except Exception as e:
            await client.disconnect()
            return f"error:{str(e)}", None
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        res, new_session = loop.run_until_complete(verify())
        loop.close()
    except Exception as e:
        return render_template_string(HTML_2FA, error=f"خطأ: {str(e)}")
    
    if res == "ok":
        data["session_string"] = new_session
        data["is_active"] = True
        save_data(data)
        return redirect("/success")
    return render_template_string(HTML_2FA, error=res[6:])

@app.route("/success")
def success():
    base_url = request.url_root.rstrip("/")
    return render_template_string(HTML_SUCCESS, base_url=base_url)

@app.route("/keepalive")
def keepalive():
    return "OK", 200

@app.route("/status")
def status():
    global active_client
    data = load_data()
    is_active = data.get("is_active", False) if data else False
    is_connected = active_client.is_connected() if active_client else False
    return {
        "is_active_in_db": is_active,
        "is_connected_in_bg": is_connected,
        "client_exists": active_client is not None
    }, 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

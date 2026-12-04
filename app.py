import os
import asyncio
import hashlib
import pickle
import threading
import time
from flask import Flask, request, render_template_string, redirect
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-please-123456")

# متغير عام عشان نحفظ فيه العميل (Client) عشان يفضل شغال في الخلفية
active_client = None

def save_data(data):
    with open("user_data.pkl", "wb") as f:
        pickle.dump(data, f)

def load_data():
    if os.path.exists("user_data.pkl"):
        try:
            with open("user_data.pkl", "rb") as f:
                return pickle.load(f)
        except:
            return {}
    return {}

# دالة الخلفية اللي هتفضل ماسكة الحساب أونلاين
def keep_online():
    global active_client
    while True:
        data = load_data()
        if data:
            try:
                api_id = data.get("api_id")
                api_hash = data.get("api_hash")
                session_name = data.get("session_name")
                
                if active_client is None:
                    # تشغيل العميل
                    active_client = TelegramClient(session_name, api_id, api_hash)
                    active_client.connect()
                    print("Background Client Connected!")
                
                # بنبعت أمر لتيليجرام إننا أونلاين (بيتكرر كل 60 ثانية)
                if active_client.is_connected():
                    try:
                        active_client.loop.run_until_complete(active_client.catch_up())
                    except:
                        pass
                        
            except Exception as e:
                print(f"Background error: {e}")
                active_client = None
        
        time.sleep(60) # بيفضل يكرر كل دقيقة

# تشغيل دالة الخلفية أول ما السيرفر يقوم
threading.Thread(target=keep_online, daemon=True).start()

HTML_MAIN = """
<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>حافظ على حسابك أونلاين 24/7</title>
<style>
* { box-sizing: border-box; }
body { font-family: 'Segoe UI', Tahoma, sans-serif; background: linear-gradient(135deg, #0c0f1e 0%, #1a1f35 100%); display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; padding: 20px; }
.container { background: #1e243b; padding: 35px 30px; border-radius: 24px; width: 100%; max-width: 480px; color: #fff; border: 1px solid #2f3a6b; }
h2 { text-align: center; margin-bottom: 30px; color: #5d9eff; font-size: 24px; }
label { display: block; margin-bottom: 8px; font-size: 14px; color: #b0c4ff; }
input { width: 100%; padding: 14px 16px; margin-bottom: 20px; border: 2px solid #2f3a6b; border-radius: 14px; background: #0f1322; color: #fff; font-size: 16px; }
input:focus { outline: none; border-color: #5d9eff; }
button { width: 100%; padding: 16px; background: #5d9eff; color: #0c0f1e; border: none; border-radius: 14px; font-size: 18px; font-weight: bold; cursor: pointer; }
button:hover { background: #7dafff; }
.note { margin-top: 25px; font-size: 13px; color: #8a9bcf; text-align: center; background: #0f1322; padding: 14px; border-radius: 14px; }
.note a { color: #5d9eff; text-decoration: none; }
.error { color: #ff6b6b; background: #2a1520; padding: 15px; border-radius: 10px; margin-bottom: 20px; }
</style>
</head>
<body>
<div class="container">
<h2>⚡ ابقَ متصل 24/7</h2>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="POST" action="/send_code">
<label>📱 رقم التليفون</label>
<input type="text" name="phone" placeholder="+201234567890" required>
<label>🆔 API ID</label>
<input type="number" name="api_id" placeholder="1234567" required>
<label>🔑 API Hash</label>
<input type="text" name="api_hash" placeholder="a1b2c3d4e5f6..." required>
<button type="submit">🚀 إرسال كود التحقق</button>
</form>
<div class="note">
📋 من <a href="https://my.telegram.org/apps" target="_blank">my.telegram.org/apps</a>
</div>
</div>
</body>
</html>
"""

HTML_CODE = """
<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="UTF-8">
<title>كود التحقق</title>
<style>
body { font-family: 'Segoe UI'; background: linear-gradient(135deg, #0c0f1e 0%, #1a1f35 100%); display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; }
.container { background: #1e243b; padding: 35px; border-radius: 24px; max-width: 420px; text-align: center; color: #fff; border: 1px solid #2f3a6b; }
input { width: 100%; padding: 16px; margin: 20px 0; background: #0f1322; border: 2px solid #2f3a6b; color: #fff; border-radius: 14px; font-size: 24px; text-align: center; letter-spacing: 8px; }
input:focus { border-color: #5d9eff; outline: none; }
button { width: 100%; padding: 16px; background: #5d9eff; color: #0c0f1e; border: none; border-radius: 14px; font-size: 18px; font-weight: bold; cursor: pointer; }
h3 { color: #5d9eff; }
.error { color: #ff6b6b; margin: 10px 0; }
</style>
</head>
<body>
<div class="container">
<h3>📲 كود التحقق</h3>
<p style="color: #b0c4ff;">تم إرسال الكود إلى تيليجرام</p>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="POST" action="/verify_code">
<input type="text" name="code" placeholder="12345" required autofocus>
<button type="submit">✅ تأكيد</button>
</form>
</div>
</body>
</html>
"""

HTML_2FA = """
<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="UTF-8">
<title>كلمة سر التحقق</title>
<style>
body { font-family: 'Segoe UI'; background: linear-gradient(135deg, #0c0f1e 0%, #1a1f35 100%); display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; }
.container { background: #1e243b; padding: 35px; border-radius: 24px; max-width: 420px; text-align: center; color: #fff; border: 1px solid #2f3a6b; }
input { width: 100%; padding: 16px; margin: 20px 0; background: #0f1322; border: 2px solid #2f3a6b; color: #fff; border-radius: 14px; font-size: 18px; text-align: center; }
input:focus { border-color: #5d9eff; outline: none; }
button { width: 100%; padding: 16px; background: #5d9eff; color: #0c0f1e; border: none; border-radius: 14px; font-size: 18px; font-weight: bold; cursor: pointer; }
h3 { color: #5d9eff; }
.error { color: #ff6b6b; margin: 10px 0; }
</style>
</head>
<body>
<div class="container">
<h3>🔐 التحقق بخطوتين</h3>
<p style="color: #b0c4ff;">أدخل كلمة سر التحقق بخطوتين</p>
{% if error %}<div class="error">{{ error }}</div>{% endif %}
<form method="POST" action="/verify_2fa">
<input type="password" name="password" placeholder="كلمة السر" required autofocus>
<button type="submit">🚀 تنشيط</button>
</form>
</div>
</body>
</html>
"""

HTML_SUCCESS = """
<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="UTF-8">
<title>تم بنجاح</title>
<style>
body { font-family: 'Segoe UI'; background: linear-gradient(135deg, #0c0f1e 0%, #1a1f35 100%); display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; padding: 20px; }
.container { background: #1e243b; padding: 35px; border-radius: 24px; max-width: 500px; text-align: center; color: #fff; border: 1px solid #2f3a6b; }
h2 { color: #5d9eff; }
code { background: #151b30; padding: 12px; border-radius: 10px; display: block; direction: ltr; color: #5d9eff; border: 1px solid #2f3a6b; margin: 15px 0; word-break: break-all; text-align: left; font-size: 13px; }
a.btn { display: inline-block; background: #5d9eff; color: #0c0f1e; padding: 12px 25px; border-radius: 30px; text-decoration: none; font-weight: bold; margin-top: 10px; }
.green { color: #00c853; font-size: 18px; }
</style>
</head>
<body>
<div class="container">
<h2>✅ تم بنجاح!</h2>
<p class="green">🟢 الحساب متصل الآن 24/7</p>
<p style="color: #b0c4ff; margin-top: 20px;">الحساب هيفضل أونلاين طول ما السيرفر شغال على Render.</p>
<code>{{ base_url }}/keepalive</code>
<a href="https://cron-job.org" target="_blank" class="btn">🔗 فتح cron-job.org</a>
</div>
</body>
</html>
"""

def make_client(api_id, api_hash, session_name):
    return TelegramClient(session_name, api_id, api_hash)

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
    
    session_name = f"session_{hashlib.md5(phone.encode()).hexdigest()}"
    
    async def send():
        client = make_client(api_id, api_hash, session_name)
        await client.connect()
        result = await client.send_code_request(phone)
        await client.disconnect()
        return result.phone_code_hash
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        phone_code_hash = loop.run_until_complete(send())
        loop.close()
    except Exception as e:
        return render_template_string(HTML_MAIN, error=f"خطأ: {str(e)}")
    
    data = {
        "phone": phone,
        "api_id": api_id,
        "api_hash": api_hash,
        "session_name": session_name,
        "phone_code_hash": phone_code_hash
    }
    save_data(data)
    
    return render_template_string(HTML_CODE)

@app.route("/verify_code", methods=["POST"])
def verify_code():
    code = request.form.get("code", "").strip()
    if not code:
        return render_template_string(HTML_CODE, error="الكود مطلوب")
    
    data = load_data()
    if not data:
        return redirect("/")
        
    phone = data.get("phone")
    api_id = data.get("api_id")
    api_hash = data.get("api_hash")
    session_name = data.get("session_name")
    phone_code_hash = data.get("phone_code_hash")
    
    async def verify():
        client = make_client(api_id, api_hash, session_name)
        await client.connect()
        try:
            await client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)
            await client.disconnect()
            return "ok"
        except SessionPasswordNeededError:
            await client.disconnect()
            return "2fa"
        except Exception as e:
            await client.disconnect()
            return f"error:{str(e)}"
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(verify())
        loop.close()
    except Exception as e:
        return render_template_string(HTML_CODE, error=f"خطأ: {str(e)}")
    
    if result == "ok":
        return redirect("/success")
    elif result == "2fa":
        return render_template_string(HTML_2FA)
    elif result.startswith("error:"):
        return render_template_string(HTML_CODE, error=result[6:])
    return redirect("/")

@app.route("/verify_2fa", methods=["POST"])
def verify_2fa():
    password = request.form.get("password", "")
    if not password:
        return render_template_string(HTML_2FA, error="كلمة السر مطلوبة")
    
    data = load_data()
    if not data:
        return redirect("/")
        
    api_id = data.get("api_id")
    api_hash = data.get("api_hash")
    session_name = data.get("session_name")
    
    async def verify():
        client = make_client(api_id, api_hash, session_name)
        await client.connect()
        try:
            await client.sign_in(password=password)
            await client.disconnect()
            return "ok"
        except Exception as e:
            await client.disconnect()
            return f"error:{str(e)}"
    
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(verify())
        loop.close()
    except Exception as e:
        return render_template_string(HTML_2FA, error=f"خطأ: {str(e)}")
    
    if result == "ok":
        return redirect("/success")
    return render_template_string(HTML_2FA, error=result[6:])

@app.route("/success")
def success():
    base_url = request.url_root.rstrip("/")
    return render_template_string(HTML_SUCCESS, base_url=base_url)

@app.route("/keepalive")
def keepalive():
    return "OK", 200

@app.route("/status")
def status():
    return {"status": "running"}, 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

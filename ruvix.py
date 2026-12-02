import urllib.request
import urllib.parse
import json
import time
import ssl
import threading
import http.server
import socketserver

ssl._create_default_https_context = ssl._create_unverified_context

TOKEN = "9113765263:AAGwpa8cTaRleDi9ZHS6WAHwJs8Vyz3GMT0"
HOST = "api" + chr(46) + "telegram" + chr(46) + "org"
URL = "https://" + "api.telegram.org/" + "b" + "o" + "t" + TOKEN + "/"
WEBAPP_URL = "https://" + "ruvix-fhzo" + chr(46) + "onrender" + chr(46) + "com"

def load_json(fn, default):
    try:
        with open(fn, "r") as f: return json.load(f)
    except Exception: return default

def save_json(fn, data):
    with open(fn, "w") as f: json.dump(data, f)

users = load_json("users.json", {})
cfg = load_json("config.json", {})
ADMIN_ID = cfg.get("admin_id")
banner_file_id = cfg.get("banner_id")

def api(method, data=None):
    req_url = "https://" + "api.telegram.org/" + "b" + "o" + "t" + TOKEN + "/" + method
    if data:
        body = json.dumps(data).encode("utf-8")
        req = urllib.request.Request(req_url, data=body, headers={"Content-Type": "application/json"})
    else:
        req = urllib.request.Request(req_url)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"ok": False, "description": e.read().decode("utf-8")}
    except Exception as e:
        return {"ok": False, "description": str(e)}

class AppHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args): pass
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if parsed.path == "/api/bal":
            uid = qs.get("uid", ["0"])[0]
            self.send_json({"balance": users.get(uid, 0)})
        elif parsed.path == "/api/setbal":
            uid = qs.get("uid", ["0"])[0]
            users[uid] = int(qs.get("bal", ["0"])[0])
            save_json("users.json", users)
            self.send_json({"ok": True})
        elif parsed.path == "/api/invoice":
            uid = qs.get("uid", ["0"])[0]
            amt = int(qs.get("amount", ["50"])[0])
            prices = json.dumps([{"label": f"Пополнение RUVIX ({amt} ⭐️)", "amount": amt}])
            res = api("createInvoiceLink", {
                "title": "Пополнение баланса в RUVIX",
                "description": f"Покупка {amt} звёзд (+5% бонус)",
                "payload": f"topup_{uid}_{amt}",
                "provider_token": "",
                "currency": "XTR",
                "prices": prices
            })
            link = res.get("result")
            if not link and uid != "0":
                api("sendInvoice", {
                    "chat_id": int(uid),
                    "title": "Пополнение баланса в RUVIX",
                    "description": f"Покупка {amt} звёзд (+5% бонус)",
                    "payload": f"topup_{uid}_{amt}",
                    "provider_token": "",
                    "currency": "XTR",
                    "prices": prices
                })
            self.send_json({"link": link, "err": res.get("description")})
        else:
            super().do_GET()

    def send_json(self, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

def run_web():
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", int(__import__("os").environ.get("PORT", 8080))), AppHandler) as httpd:
        httpd.serve_forever()

threading.Thread(target=run_web, daemon=True).start()
print("RUVIX (Оплата XTR починена) запущен!")
offset = 0

while True:
    try:
        updates = api("getUpdates", {"offset": offset, "timeout": 20})
        for upd in updates.get("result", []):
            offset = upd["update_id"] + 1
            if "pre_checkout_query" in upd:
                api("answerPreCheckoutQuery", {"pre_checkout_query_id": upd["pre_checkout_query"]["id"], "ok": True})
            elif "message" in upd:
                msg = upd["message"]
                chat_id = msg["chat"]["id"]
                user_id = str(msg["from"]["id"])
                if "successful_payment" in msg:
                    stars = msg["successful_payment"]["total_amount"]
                    bonus = int(stars * 0.05)
                    users[user_id] = users.get(user_id, 0) + stars + bonus
                    save_json("users.json", users)
                    api("sendMessage", {"chat_id": chat_id, "text": f"✅ Зачислено <b>{stars + bonus} ⭐️</b> (бонус +{bonus} ⭐️)!", "parse_mode": "HTML"})
                elif "photo" in msg and (ADMIN_ID is None or int(user_id) == ADMIN_ID):
                    ADMIN_ID = int(user_id)
                    banner_file_id = msg["photo"][-1]["file_id"]
                    save_json("config.json", {"admin_id": ADMIN_ID, "banner_id": banner_file_id})
                    api("sendMessage", {"chat_id": chat_id, "text": "🔒 Баннер RUVIX закреплён!"})
                elif msg.get("text") == "/start":
                    kb = json.dumps({"inline_keyboard": [[{"text": "🚀 ИГРАТЬ В RUVIX", "web_app": {"url": WEBAPP_URL}}]]})
                    text = "🔮 <b>RUVIX — игры с Telegram Stars</b>\n\n<blockquote>⚡️ Апгрейд от 1 ⭐️ до ×10\n💎 Бонус +5% к пополнению</blockquote>\n\nЖми кнопку ниже 👇"
                    if banner_file_id:
                        api("sendPhoto", {"chat_id": chat_id, "photo": banner_file_id, "caption": text, "reply_markup": json.loads(kb), "parse_mode": "HTML"})
                    else:
                        api("sendMessage", {"chat_id": chat_id, "text": text, "reply_markup": json.loads(kb), "parse_mode": "HTML"})
    except Exception:
        time.sleep(3)

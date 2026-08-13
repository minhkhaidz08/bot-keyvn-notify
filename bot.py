import os
import time
import requests
import threading
from datetime import datetime, timezone
from dotenv import load_dotenv
from http.server import BaseHTTPRequestHandler, HTTPServer

# Load config từ biến môi trường (hoặc file .env nếu chạy local)
load_dotenv()

SUPABASE_URL = os.getenv('SUPABASE_URL')
SUPABASE_KEY = os.getenv('SUPABASE_ANON_KEY')
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

if not all([SUPABASE_URL, SUPABASE_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID]):
    print("Loi: Ban chua cau hinh du bien moi truong", flush=True)
    print("Vui long cau hinh SUPABASE_URL, SUPABASE_ANON_KEY, TELEGRAM_BOT_TOKEN, va TELEGRAM_CHAT_ID", flush=True)
    exit(1)

HEADERS = {
    'apikey': SUPABASE_KEY,
    'Authorization': f'Bearer {SUPABASE_KEY}',
    'Content-Type': 'application/json'
}

class DummyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b"Bot Telegram dang hoat dong binh thuong!")

def run_dummy_server():
    port = int(os.environ.get('PORT', 8080))
    server = HTTPServer(('0.0.0.0', port), DummyHandler)
    print(f"Da bat Web Server gia lap tren port {port} de Render khong bao loi.", flush=True)
    server.serve_forever()

def send_telegram_message(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        'chat_id': TELEGRAM_CHAT_ID,
        'text': text,
        'parse_mode': 'HTML'
    }
    try:
        response = requests.post(url, json=payload)
        if not response.ok:
            print(f"Loi gui Telegram: {response.text}", flush=True)
    except Exception as e:
        print(f"Loi gui Telegram: {e}", flush=True)

def check_supabase():
    try:
        url = f"{SUPABASE_URL}/rest/v1/users?limit=1"
        res = requests.get(url, headers=HEADERS, timeout=5)
        if res.ok: return "🟢 Hoạt động tốt"
        return f"🔴 Lỗi HTTP {res.status_code}"
    except:
        return "🔴 Mất kết nối mạng"

last_update_id = 0
def handle_telegram_updates():
    global last_update_id
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates?offset={last_update_id}&timeout=5"
    try:
        res = requests.get(url, timeout=10)
        data = res.json()
        if data.get('ok'):
            for update in data.get('result', []):
                last_update_id = update['update_id'] + 1
                msg = update.get('message', {})
                text = msg.get('text', '').strip().lower()
                chat_id = msg.get('chat', {}).get('id')
                
                # Chỉ phản hồi nếu đúng là chủ bot (admin) nhắn
                if str(chat_id) == str(TELEGRAM_CHAT_ID) and text in ['ping', '/ping']:
                    db_status = check_supabase()
                    reply = (
                        f"🏓 <b>PONG!</b>\n"
                        f"━━━━━━━━━━━━━━━━━━\n"
                        f"📡 <b>Database:</b> {db_status}\n"
                        f"⚡ <b>Trạng thái Bot:</b> 🟢 Đang cắm chốt 24/24\n"
                        f"⏱ <b>Thời gian:</b> {datetime.now().strftime('%H:%M:%S %d/%m/%Y')}\n"
                        f"━━━━━━━━━━━━━━━━━━"
                    )
                    send_telegram_message(reply)
    except Exception as e:
        print(f"Loi khi lay tin nhan tu Telegram: {e}", flush=True)

def main():
    # Chạy Web Server giả lập ở một luồng (thread) chạy ngầm để qua mặt Render
    threading.Thread(target=run_dummy_server, daemon=True).start()

    print(f"Bot lang nghe lenh Telegram dang chay...", flush=True)
    print("Vui long giu cua so nay de bot tiep tuc phuc vu.\n", flush=True)
    
    while True:
        try:
            # Lắng nghe tin nhắn từ Telegram (để xử lý lệnh /ping)
            handle_telegram_updates()
        except Exception as e:
            print(f"Loi: {e}", flush=True)
            
        time.sleep(2)

if __name__ == '__main__':
    main()

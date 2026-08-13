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
    print("❌ Lỗi: Bạn chưa cấu hình đủ biến môi trường")
    print("Vui lòng cấu hình SUPABASE_URL, SUPABASE_ANON_KEY, TELEGRAM_BOT_TOKEN, và TELEGRAM_CHAT_ID")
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
    print(f"🌐 Đã bật Web Server giả lập trên port {port} để Render không báo lỗi.")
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
            print(f"Lỗi gửi Telegram: {response.text}")
    except Exception as e:
        print(f"Lỗi gửi Telegram: {e}")

def get_new_orders(last_check):
    url = f"{SUPABASE_URL}/rest/v1/orders?created_at=gt.{last_check}&select=*,user:users(email)"
    res = requests.get(url, headers=HEADERS)
    if not res.ok:
        print(f"Lỗi lấy orders: {res.text}")
    return res.json() if res.ok else []

def get_new_custom_orders(last_check):
    url = f"{SUPABASE_URL}/rest/v1/custom_orders?created_at=gt.{last_check}&select=*,user:users(email)"
    res = requests.get(url, headers=HEADERS)
    if not res.ok:
        print(f"Lỗi lấy custom_orders: {res.text}")
    return res.json() if res.ok else []

def format_money(amount):
    return "{:,.0f}".format(amount).replace(',', '.') + 'đ'

def check_supabase():
    try:
        url = f"{SUPABASE_URL}/rest/v1/orders?limit=1"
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
        print(f"Lỗi khi lấy tin nhắn từ Telegram: {e}")

def main():
    # Chạy Web Server giả lập ở một luồng (thread) chạy ngầm để qua mặt Render
    threading.Thread(target=run_dummy_server, daemon=True).start()

    print(f"🚀 Bot thông báo Telegram đang chạy... (Quét mỗi 5 giây)")
    print("Vui lòng giữ cửa sổ này để bot liên tục kiểm tra đơn hàng mới.\n")
    
    # Lấy thời điểm hiện tại (UTC)
    last_check = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    
    while True:
        try:
            # Lắng nghe tin nhắn từ Telegram (để xử lý lệnh /ping)
            handle_telegram_updates()

            # Lấy đơn hàng mới
            orders = get_new_orders(last_check)
            custom_orders = get_new_custom_orders(last_check)
            
            # Cập nhật mốc thời gian nếu có đơn mới
            all_orders = orders + custom_orders
            if all_orders:
                # Cập nhật mốc thời gian để không thông báo trùng
                last_check = max([o['created_at'] for o in all_orders])

                # Gửi thông báo cho từng đơn hàng tức thì
                for o in orders:
                    msg = (
                        f"🛒 <b>CÓ ĐƠN MUA KEY MỚI</b>\n"
                        f"━━━━━━━━━━━━━━━━━━\n"
                        f"🏷 <b>Mã đơn:</b>\n"
                        f"👉 <code>{o.get('order_code')}</code>\n\n"
                        f"👤 <b>Khách hàng:</b>\n"
                        f"👉 {o.get('user', {}).get('email', 'Không rõ')}\n\n"
                        f"📦 <b>Sản phẩm:</b>\n"
                        f"👉 <b>{o.get('product_name')}</b>\n\n"
                        f"🔖 <b>Loại key:</b>\n"
                        f"👉 {o.get('variant_name') or 'Mặc định'}\n\n"
                        f"🔑 <b>Key đã giao:</b>\n"
                        f"👉 <code>{o.get('key_value')}</code>\n\n"
                        f"💰 <b>Thành tiền:</b>\n"
                        f"👉 {format_money(o.get('price', 0))}\n\n"
                        f"✅ <b>Trạng thái:</b>\n"
                        f"👉 Đã thanh toán tự động\n"
                        f"━━━━━━━━━━━━━━━━━━"
                    )
                    send_telegram_message(msg)
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Đã gửi thông báo đơn: {o.get('order_code')}")
                
                # Gửi thông báo cho đơn đặt mua trước
                for c in custom_orders:
                    msg = (
                        f"📦 <b>CÓ ĐƠN ĐẶT HÀNG MỚI</b>\n"
                        f"━━━━━━━━━━━━━━━━━━\n"
                        f"🏷 <b>Mã đơn:</b>\n"
                        f"👉 <code>{c.get('order_code')}</code>\n\n"
                        f"👤 <b>Khách hàng:</b>\n"
                        f"👉 {c.get('user', {}).get('email', 'Không rõ')}\n\n"
                        f"📦 <b>Sản phẩm:</b>\n"
                        f"👉 <b>{c.get('product_name')}</b>\n\n"
                        f"📊 <b>Số lượng:</b>\n"
                        f"👉 {c.get('qty', 1)}\n\n"
                        f"💰 <b>Thành tiền:</b>\n"
                        f"👉 {format_money(c.get('paid_amount', 0))}\n\n"
                        f"📝 <b>Ghi chú:</b>\n"
                        f"👉 {c.get('note') or 'Không có'}\n\n"
                        f"⏳ <b>Trạng thái:</b>\n"
                        f"👉 Chờ Admin vào giao key\n"
                        f"━━━━━━━━━━━━━━━━━━"
                    )
                    send_telegram_message(msg)
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Đã gửi thông báo đơn đặt: {c.get('order_code')}")
                
        except Exception as e:
            print(f"Lỗi khi quét: {e}")
            
        time.sleep(5)

if __name__ == '__main__':
    main()

import os
import time
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv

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

def main():
    print(f"🚀 Bot thông báo Telegram đang chạy... (Quét mỗi 10 giây)")
    print("Vui lòng giữ cửa sổ này để bot liên tục kiểm tra đơn hàng mới.\n")
    
    # Lấy thời điểm hiện tại (UTC)
    last_check = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    
    while True:
        try:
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
            
        time.sleep(10)

if __name__ == '__main__':
    main()

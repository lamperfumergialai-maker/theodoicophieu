from flask import Flask, render_template
import requests
import re
from datetime import datetime, timedelta, timezone

app = Flask(__name__)

# Cấu hình vùng mục tiêu của bạn
VNINDEX_RANGE = (1550.0, 1600.0)
TARGETS = {
    "HPG": 14.0,
    "MBB": 12.0,
    "VPB": 18.0,
    "TCB": 17.0,
    "MWG": 58.0,
    "SSI": 16.0,
    "VIX": None,
    "VCI": None
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8"
}

def lay_gia_tu_cafef(ticker):
    """Đọc dữ liệu trực tiếp từ trang CafeF (Đã xác nhận kết nối 200 OK trên Render)"""
    try:
        if ticker == "VNINDEX":
            url = "https://cafef.vn"
        else:
            url = f"https://cafef.vn{ticker}-1.chn"
            
        res = requests.get(url, headers=HEADERS, timeout=10)
        if res.status_code == 200:
            # Xóa toàn bộ thẻ HTML để lấy chuỗi văn bản thuần túy
            clean_text = re.sub(r'<[^>]+>', ' ', res.text)
            # Chuẩn hóa khoảng trắng
            clean_text = re.sub(r'\s+', ' ', clean_text)
            
            # Tìm định dạng ngày giao dịch gần nhất (VD: 07/12/2026) và lấy con số ngay phía sau nó
            match = re.search(r'\b\d{2}/\d{2}/\d{4}\b\s+([\d,\.]+)', clean_text)
            if match:
                gia_str = match.group(1).replace(",", "")
                gia = float(gia_str)
                if gia > 0:
                    return gia, "OK (CafeF)"
        return 0.0, f"HTTP:{res.status_code}"
    except Exception as e:
        return 0.0, f"Err:{type(e).__name__}"

def lay_du_lieu_va_doi_chieu():
    vn_tz = timezone(timedelta(hours=7))
    now_str = datetime.now(vn_tz).strftime("%H:%M:%S - %d/%m/%Y")
    
    # 1. Kiểm tra VN-Index
    vni, vni_msg = lay_gia_tu_cafef("VNINDEX")
    min_vni, max_vni = VNINDEX_RANGE

    if vni == 0:
        vni_info = {"score": "N/A", "status": f"Lỗi đọc dữ liệu ({vni_msg})", "in_range": False}
    elif min_vni <= vni <= max_vni:
        vni_info = {"score": f"{vni:,.2f}", "status": f"✅ NẰM TRONG VÙNG MỤC TIÊU ({min_vni} - {max_vni})", "in_range": True}
    else:
        diff_vni = f"Thấp hơn {min_vni - vni:.2f}đ" if vni < min_vni else f"Cao hơn {vni - max_vni:.2f}đ"
        vni_info = {"score": f"{vni:,.2f}", "status": f"⚠️ Ngoài vùng mục tiêu ({diff_vni})", "in_range": False}

    # 2. Kiểm tra từng mã cổ phiếu
    results = []
    for sym, target in TARGETS.items():
        price, msg = lay_gia_tu_cafef(sym)
        if price == 0:
            results.append({
                "sym": sym, 
                "price": "N/A", 
                "target": f"{target}k" if target else "---", 
                "diff": "---", 
                "badge": f"Lỗi ({msg})", 
                "type": "wait"
            })
            continue

        if target is not None:
            diff = price - target
            diff_str = f"{diff:+.2f}k"
            if price <= target:
                badge, b_type = "🎯 ĐẠT VÙNG MUA", "buy"
            else:
                badge, b_type = "⏳ Chờ giảm thêm", "wait"
            target_str = f"{target:.2f}k"
        else:
            diff_str, badge, b_type, target_str = "---", "👀 Theo dõi", "watch", "---"

        results.append({
            "sym": sym,
            "price": f"{price:.2f}k",
            "target": target_str,
            "diff": diff_str,
            "badge": badge,
            "type": b_type
        })

    return {"time": now_str, "vni": vni_info, "stocks": results}

@app.route("/")
def index():
    data = lay_du_lieu_va_doi_chieu()
    return render_template("index.html", data=data)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

from flask import Flask, render_template
import requests
import re
from datetime import datetime, timedelta, timezone

app = Flask(__name__)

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

def lay_gia_tu_web(ticker):
    """Quét giá trực tiếp từ giao diện Web tài chính (Vượt qua chặn API)"""
    logs = []

    # --- NGUỒN 1: API CÔNG KHAI CỦA SIMPLIZE (Rất mở, dữ liệu chuẩn HOSE) ---
    try:
        url1 = f"https://simplize.vn{ticker}"
        r1 = requests.get(url1, headers=HEADERS, timeout=8)
        if r1.status_code == 200:
            data = r1.json().get("data", {})
            gia = float(data.get("priceClose") or data.get("priceRefer") or 0)
            if gia > 0:
                return (gia / 1000.0 if ticker != "VNINDEX" and gia > 500 else gia), "OK (Simplize)"
        logs.append(f"SMP:{r1.status_code}")
    except Exception as e:
        logs.append(f"SMP_Err:{type(e).__name__}")

    # --- NGUỒN 2: QUÉT TRỰC TIẾP TRANG WEB CAFEF (s.cafef.vn - Dùng HTTP chuẩn) ---
    try:
        if ticker == "VNINDEX":
            url2 = "https://cafef.vn"
        else:
            url2 = f"https://cafef.vn{ticker}-1.chn"
            
        r2 = requests.get(url2, headers=HEADERS, timeout=8)
        if r2.status_code == 200:
            # Tìm con số giá đóng cửa/khớp lệnh đầu tiên trong bảng dữ liệu HTML
            html = r2.text
            # Mẫu tìm giá trong bảng lịch sử giao dịch CafeF
            matches = re.findall(r'<td class="Item_Price10"[^>]*>\s*([\d,\.]+)\s*</td>', html)
            if matches:
                gia_str = matches[0].replace(",", "")
                gia = float(gia_str)
                if gia > 0:
                    return gia, "OK (CafeF Web)"
        logs.append(f"CFW:{r2.status_code}")
    except Exception as e:
        logs.append(f"CFW_Err:{type(e).__name__}")

    # --- NGUỒN 3: API BẢNG GIÁ MBS / CHỨNG KHOÁN MB ---
    try:
        if ticker == "VNINDEX":
            url3 = "https://vps.com.vn"
        else:
            url3 = f"https://vps.com.vn{ticker}"
        r3 = requests.get(url3, headers=HEADERS, timeout=8)
        if r3.status_code == 200:
            d3 = r3.json()
            if isinstance(d3, list) and len(d3) > 0:
                gia = float(d3[0].get("lastPrice") or d3[0].get("cIndex") or d3[0].get("r") or 0)
                if gia > 0:
                    return (gia / 1000.0 if ticker != "VNINDEX" and gia > 500 else gia), "OK (VPS)"
        logs.append(f"VPS:{r3.status_code}")
    except Exception as e:
        logs.append(f"VPS_Err:{type(e).__name__}")

    return 0.0, " | ".join(logs)

def lay_du_lieu_va_doi_chieu():
    vn_tz = timezone(timedelta(hours=7))
    now_str = datetime.now(vn_tz).strftime("%H:%M:%S - %d/%m/%Y")
    
    # 1. Kiểm tra VN-Index
    vni, vni_msg = lay_gia_tu_web("VNINDEX")
    min_vni, max_vni = VNINDEX_RANGE

    if vni == 0:
        vni_info = {"score": "N/A", "status": f"Lỗi kết nối ({vni_msg})", "in_range": False}
    elif min_vni <= vni <= max_vni:
        vni_info = {"score": f"{vni:,.2f}", "status": f"✅ NẰM TRONG VÙNG MỤC TIÊU ({min_vni} - {max_vni}) [{vni_msg}]", "in_range": True}
    else:
        diff_vni = f"Thấp hơn {min_vni - vni:.2f}đ" if vni < min_vni else f"Cao hơn {vni - max_vni:.2f}đ"
        vni_info = {"score": f"{vni:,.2f}", "status": f"⚠️ Ngoài vùng mục tiêu ({diff_vni}) [{vni_msg}]", "in_range": False}

    # 2. Kiểm tra từng mã cổ phiếu
    results = []
    for sym, target in TARGETS.items():
        price, msg = lay_gia_tu_web(sym)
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

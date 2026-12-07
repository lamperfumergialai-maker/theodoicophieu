from flask import Flask, render_template
import requests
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
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://ssi.com.vn",
    "Referer": "https://ssi.com.vn"
}

def lay_toan_bo_thi_truong():
    vni = 0.0
    stocks = {}
    logs = []

    # --- NGUỒN 1: API BẢNG GIÁ SSI IBOARD (Chuẩn JSON, tốc độ cao) ---
    try:
        # 1. Lấy điểm VN-Index từ SSI
        url_idx = "https://ssi.com.vn"
        r_idx = requests.get(url_idx, headers=HEADERS, timeout=8)
        if r_idx.status_code == 200:
            data_idx = r_idx.json().get("data", {})
            vni = float(data_idx.get("indexValue") or data_idx.get("prevIndexValue") or 0)
        else:
            logs.append(f"SSI_Idx:{r_idx.status_code}")

        # 2. Lấy toàn bộ mã cổ phiếu sàn HOSE từ SSI trong 1 lần gọi duy nhất
        url_hose = "https://ssi.com.vn"
        r_hose = requests.get(url_hose, headers=HEADERS, timeout=10)
        if r_hose.status_code == 200:
            for item in r_hose.json().get("data", []):
                sym = str(item.get("stockSymbol", "")).upper()
                if sym in TARGETS:
                    # matchedPrice là giá khớp, refPrice là giá tham chiếu (đơn vị: đồng)
                    gia = float(item.get("matchedPrice") or item.get("refPrice") or 0)
                    if gia > 0:
                        stocks[sym] = gia / 1000.0 if gia > 500 else gia
            if vni > 0 or stocks:
                return vni, stocks, "OK (SSI iBoard)"
        else:
            logs.append(f"SSI_Stk:{r_hose.status_code}")
    except Exception as e:
        logs.append(f"SSI_Err:{type(e).__name__}")

    # --- NGUỒN 2: DỰ PHÒNG QUA API CAFEF (Thêm Header XMLHttpRequest để lấy JSON chuẩn) ---
    try:
        cf_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": "https://cafef.vn"
        }
        r_cf = requests.get("https://cafef.vn", headers=cf_headers, timeout=8)
        if r_cf.status_code == 200:
            # Xử lý trường hợp CafeF trả về chuỗi có ký tự lạ ở đầu (BOM)
            text_data = r_cf.text.strip().lstrip('\ufeff')
            import json
            for item in json.loads(text_data):
                sym = str(item.get("a", "")).upper()
                if sym in TARGETS:
                    gia = float(item.get("l") or item.get("b") or 0)
                    if gia > 0:
                        stocks[sym] = gia
            if stocks:
                return vni, stocks, "OK (CafeF)"
        logs.append(f"CF:{r_cf.status_code}")
    except Exception as e:
        logs.append(f"CF_Err:{type(e).__name__}")

    return vni, stocks, " | ".join(logs)

def lay_du_lieu_va_doi_chieu():
    vn_tz = timezone(timedelta(hours=7))
    now_str = datetime.now(vn_tz).strftime("%H:%M:%S - %d/%m/%Y")
    
    vni, stocks_price, status_msg = lay_toan_bo_thi_truong()
    min_vni, max_vni = VNINDEX_RANGE

    if vni == 0:
        vni_info = {"score": "N/A", "status": f"Chưa lấy được điểm ({status_msg})", "in_range": False}
    elif min_vni <= vni <= max_vni:
        vni_info = {"score": f"{vni:,.2f}", "status": f"✅ NẰM TRONG VÙNG MỤC TIÊU ({min_vni} - {max_vni})", "in_range": True}
    else:
        diff_vni = f"Thấp hơn {min_vni - vni:.2f}đ" if vni < min_vni else f"Cao hơn {vni - max_vni:.2f}đ"
        vni_info = {"score": f"{vni:,.2f}", "status": f"⚠️ Ngoài vùng mục tiêu ({diff_vni})", "in_range": False}

    results = []
    for sym, target in TARGETS.items():
        price = stocks_price.get(sym, 0)
        if price == 0:
            results.append({
                "sym": sym, 
                "price": "N/A", 
                "target": f"{target}k" if target else "---", 
                "diff": "---", 
                "badge": "Chưa có giá", 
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

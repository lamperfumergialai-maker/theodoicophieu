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
    "Referer": "https://cafef.vn"
}

def lay_toan_bo_thi_truong():
    """Lấy cả VN-Index và 8 mã CP chỉ bằng 1 lần kết nối duy nhất"""
    vni = 0.0
    stocks = {}
    debug_msg = ""

    # --- CÁCH 1: LẤY TỪ API BẢNG GIÁ CAFEF (banggia.cafef.vn) ---
    try:
        # 1. Lấy điểm các chỉ số (VN-Index)
        r_idx = requests.get("https://cafef.vn", headers=HEADERS, timeout=8)
        if r_idx.status_code == 200:
            for item in r_idx.json():
                if str(item.get("index", "")).upper() in ["VNINDEX", "VN-INDEX", "10"]:
                    vni = float(item.get("value") or item.get("cIndex") or 0)
                    break

        # 2. Lấy toàn bộ cổ phiếu sàn HOSE trong 1 lần gọi
        r_stk = requests.get("https://cafef.vn", headers=HEADERS, timeout=8)
        if r_stk.status_code == 200:
            for item in r_stk.json():
                sym = str(item.get("a", "")).upper() # Mã CP
                if sym in TARGETS:
                    # 'l' là giá khớp gần nhất, 'b' là giá tham chiếu nếu chưa khớp
                    gia = float(item.get("l") or item.get("b") or 0)
                    stocks[sym] = gia
            if vni > 0 or stocks:
                return vni, stocks, "OK (Bảng giá CafeF)"
        debug_msg += f"BG_CF:{r_stk.status_code} "
    except Exception as e:
        debug_msg += f"BG_CF_Err:{type(e).__name__} "

    # --- CÁCH 2: DỰ PHÒNG QUA API BẢNG GIÁ VNDIRECT (finfo-api / priceboard) ---
    try:
        symbols = ",".join(TARGETS.keys())
        url_vnd = f"https://vndirect.com.vn:{symbols}&size={len(TARGETS)}"
        r_vnd = requests.get(url_vnd, headers={"User-Agent": "Mozilla/5.0"}, timeout=8)
        if r_vnd.status_code == 200:
            for item in r_vnd.json().get("data", []):
                stocks[item["code"]] = float(item.get("close", 0))
            if stocks:
                return vni, stocks, "OK (VNDirect)"
        debug_msg += f"VND:{r_vnd.status_code}"
    except Exception as e:
        debug_msg += f"VND_Err:{type(e).__name__}"

    return vni, stocks, debug_msg.strip()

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

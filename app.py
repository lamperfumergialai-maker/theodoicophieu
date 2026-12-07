from flask import Flask, render_template
import requests
from datetime import datetime, timedelta, timezone

app = Flask(__name__)

# Cấu hình vùng mục tiêu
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

def lay_du_lieu_va_doi_chieu():
    headers = {"User-Agent": "Mozilla/5.0"}
    # Lấy giờ Việt Nam (UTC+7) vì server Render đặt ở nước ngoài
    vn_tz = timezone(timedelta(hours=7))
    now_str = datetime.now(vn_tz).strftime("%H:%M:%S - %d/%m/%Y")
    
    # 1. Lấy điểm VN-Index (Logic của index1)
    vni = 0.0
    try:
        url_vni = "https://vndirect.com.vn"
        res_vni = requests.get(url_vni, headers=headers, timeout=8).json()
        if res_vni.get("data"):
            vni = float(res_vni["data"][0]["close"])
    except Exception:
        pass

    # Đánh giá VN-Index
    min_vni, max_vni = VNINDEX_RANGE
    if vni == 0:
        vni_info = {"score": "N/A", "status": "Lỗi kết nối dữ liệu", "in_range": False}
    elif min_vni <= vni <= max_vni:
        vni_info = {"score": f"{vni:,.2f}", "status": f"✅ NẰM TRONG VÙNG MỤC TIÊU ({min_vni} - {max_vni})", "in_range": True}
    else:
        diff_vni = f"Thấp hơn {min_vni - vni:.2f}đ" if vni < min_vni else f"Cao hơn {vni - max_vni:.2f}đ"
        vni_info = {"score": f"{vni:,.2f}", "status": f"⚠️ Ngoài vùng mục tiêu ({diff_vni})", "in_range": False}

    # 2. Lấy giá cổ phiếu (Logic của index1)
    stocks_price = {}
    try:
        symbols_str = ",".join(TARGETS.keys())
        url_stocks = f"https://vndirect.com.vn:{symbols_str}&size={len(TARGETS)}"
        res_stocks = requests.get(url_stocks, headers=headers, timeout=8).json()
        for item in res_stocks.get("data", []):
            stocks_price[item["code"]] = float(item.get("close", 0))
    except Exception:
        pass

    # 3. Đối chiếu từng mã (Logic của index chính)
    results = []
    for sym, target in TARGETS.items():
        price = stocks_price.get(sym, 0)
        if price == 0:
            results.append({"sym": sym, "price": "N/A", "target": f"{target}k" if target else "---", "diff": "---", "badge": "Lỗi giá", "type": "wait"})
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

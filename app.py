from flask import Flask, render_template
import requests
import time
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

def lay_gia_tu_tcbs(ticker):
    """Lấy giá đóng cửa/khớp lệnh gần nhất từ API công khai của TCBS (Không chặn IP nước ngoài)"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json",
        "Referer": "https://tcbs.com.vn"
    }
    try:
        # Lấy nến ngày gần nhất (countBack=2 để đảm bảo luôn có dữ liệu kể cả cuối tuần/nghỉ lễ)
        to_ts = int(time.time())
        url = f"https://tcbs.com.vn{ticker}&type=stock&resolution=D&to={to_ts}&countBack=2"
        if ticker == "VNINDEX":
            url = f"https://tcbs.com.vn{to_ts}&countBack=2"
            
        res = requests.get(url, headers=headers, timeout=8)
        if res.status_code == 200:
            data = res.json().get("data", [])
            if data:
                # Lấy giá close của phiên mới nhất
                gia = float(data[-1]["close"])
                # TCBS trả về giá cổ phiếu đơn vị đồng (VD: 14500), cần chia 1000 để ra nghìn đồng (14.5)
                if ticker != "VNINDEX" and gia > 500:
                    gia = gia / 1000.0
                return gia
    except Exception as e:
        print(f"Lỗi lấy mã {ticker}: {e}")
    return 0.0

def lay_du_lieu_va_doi_chieu():
    vn_tz = timezone(timedelta(hours=7))
    now_str = datetime.now(vn_tz).strftime("%H:%M:%S - %d/%m/%Y")
    
    # 1. Lấy điểm VN-Index
    vni = lay_gia_tu_tcbs("VNINDEX")

    min_vni, max_vni = VNINDEX_RANGE
    if vni == 0:
        vni_info = {"score": "N/A", "status": "Lỗi kết nối dữ liệu", "in_range": False}
    elif min_vni <= vni <= max_vni:
        vni_info = {"score": f"{vni:,.2f}", "status": f"✅ NẰM TRONG VÙNG MỤC TIÊU ({min_vni} - {max_vni})", "in_range": True}
    else:
        diff_vni = f"Thấp hơn {min_vni - vni:.2f}đ" if vni < min_vni else f"Cao hơn {vni - max_vni:.2f}đ"
        vni_info = {"score": f"{vni:,.2f}", "status": f"⚠️ Ngoài vùng mục tiêu ({diff_vni})", "in_range": False}

    # 2. Lấy giá và đối chiếu từng mã cổ phiếu
    results = []
    for sym, target in TARGETS.items():
        price = lay_gia_tu_tcbs(sym)
        if price == 0:
            results.append({
                "sym": sym, 
                "price": "N/A", 
                "target": f"{target}k" if target else "---", 
                "diff": "---", 
                "badge": "Lỗi giá", 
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

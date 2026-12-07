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

def lay_gia_tu_yahoo(ticker):
    """Lấy giá từ máy chủ quốc tế Yahoo Finance (Không bị chặn IP nước ngoài của Render)"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    }
    # Định dạng mã chuẩn của Yahoo Finance cho sàn Việt Nam
    yf_symbol = "^VNINDEX.VN" if ticker == "VNINDEX" else f"{ticker}.VN"
    url = f"https://yahoo.com{yf_symbol}?interval=1d&range=5d"
    
    try:
        res = requests.get(url, headers=headers, timeout=8)
        if res.status_code == 200:
            data = res.json()
            result = data["chart"]["result"][0]
            # Lấy giá khớp gần nhất từ meta hoặc nến đóng cửa cuối cùng
            gia = result["meta"].get("regularMarketPrice")
            if not gia:
                closes = [c for c in result["indicators"]["quote"][0]["close"] if c is not None]
                gia = closes[-1] if closes else 0
                
            gia = float(gia)
            # Yahoo trả về đơn vị đồng (VD: 14500.0), chia 1000 để quy đổi ra nghìn đồng (14.5k)
            if ticker != "VNINDEX" and gia > 500:
                gia = gia / 1000.0
            return gia
    except Exception as e:
        print(f"Lỗi lấy {yf_symbol}: {e}")
    return 0.0

def lay_du_lieu_va_doi_chieu():
    vn_tz = timezone(timedelta(hours=7))
    now_str = datetime.now(vn_tz).strftime("%H:%M:%S - %d/%m/%Y")
    
    # 1. Lấy điểm VN-Index
    vni = lay_gia_tu_yahoo("VNINDEX")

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
        price = lay_gia_tu_yahoo(sym)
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

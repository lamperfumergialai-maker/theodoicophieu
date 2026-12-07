from flask import Flask, render_template, jsonify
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
    "Accept-Language": "en-US,en;q=0.9"
}

def lay_gia_google_finance(symbol):
    """Lấy giá trực tiếp từ Google Finance (Hạ tầng Google toàn cầu, Render gọi 100% thành công)"""
    try:
        # Mã chuẩn trên Google Finance cho sàn HOSE Việt Nam
        gf_ticker = "VNINDEX:INDEXHOSE" if symbol == "VNINDEX" else f"{symbol}:HOSE"
        url = f"https://google.com{gf_ticker}"
        
        res = requests.get(url, headers=HEADERS, timeout=8)
        if res.status_code == 200:
            # Tìm giá trị nằm trong thuộc tính data-last-price="..." của Google Finance
            match = re.search(r'data-last-price="([\d\.]+)"', res.text)
            if match:
                gia = float(match.group(1))
                # Quy đổi từ đồng sang nghìn đồng cho cổ phiếu (VD: 14500 -> 14.5)
                if symbol != "VNINDEX" and gia > 500:
                    gia = gia / 1000.0
                return gia
    except Exception as e:
        print(f"Lỗi lấy {symbol}: {e}")
    return 0.0

@app.route("/api/data")
def api_data():
    vni = lay_gia_google_finance("VNINDEX")
    stocks = {}
    for sym in TARGETS.keys():
        stocks[sym] = lay_gia_google_finance(sym)

    vn_tz = timezone(timedelta(hours=7))
    now_str = datetime.now(vn_tz).strftime("%H:%M:%S - %d/%m/%Y")

    return jsonify({
        "time": now_str,
        "vni": vni,
        "stocks": stocks
    })

@app.route("/")
def index():
    return render_template("index.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

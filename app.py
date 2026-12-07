from flask import Flask, render_template, jsonify
import requests
import urllib.parse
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

def goi_qua_proxy(target_url):
    """Dùng cổng trung gian miễn phí để vượt qua tường lửa chặn IP nước ngoài"""
    proxies = [
        f"https://allorigins.win{urllib.parse.quote(target_url)}",
        f"https://codetabs.com{urllib.parse.quote(target_url)}"
    ]
    for proxy_url in proxies:
        try:
            res = requests.get(proxy_url, timeout=10)
            if res.status_code == 200:
                return res.json()
        except Exception:
            continue
    return None

@app.route("/api/data")
def api_data():
    vni = 0.0
    stocks = {}

    # 1. Lấy điểm VN-Index từ VNDirect qua Proxy
    url_vni = "https://vndirect.com.vn"
    data_vni = goi_qua_proxy(url_vni)
    if data_vni and data_vni.get("data"):
        vni = float(data_vni["data"][0].get("close", 0))

    # 2. Lấy giá 8 mã cổ phiếu cùng lúc
    symbols = ",".join(TARGETS.keys())
    url_stocks = f"https://vndirect.com.vn:{symbols}&size=8"
    data_stocks = goi_qua_proxy(url_stocks)
    if data_stocks and data_stocks.get("data"):
        for item in data_stocks["data"]:
            stocks[item["code"]] = float(item.get("close", 0))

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

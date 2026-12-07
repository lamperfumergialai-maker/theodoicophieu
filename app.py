from flask import Flask, render_template
from datetime import datetime, timedelta, timezone
from vnstock import Vnstock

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

def lay_du_lieu_va_doi_chieu():
    vn_tz = timezone(timedelta(hours=7))
    now_str = datetime.now(vn_tz).strftime("%H:%M:%S - %d/%m/%Y")
    
    vni = 0.0
    stocks_price = {}
    error_log = ""

    # 1. Lấy điểm VN-Index qua thư viện vnstock (Nguồn VCI/TCBS tự động)
    try:
        stock_vni = Vnstock().stock(symbol='VNINDEX', source='VCI')
        today_str = datetime.now(vn_tz).strftime('%Y-%m-%d')
        start_str = (datetime.now(vn_tz) - timedelta(days=7)).strftime('%Y-%m-%d')
        df_vni = stock_vni.quote.history(start=start_str, end=today_str, interval='1D')
        if not df_vni.empty:
            vni = float(df_vni['close'].iloc[-1])
    except Exception as e:
        error_log += f"VNI: {str(e)[:40]} | "

    # 2. Lấy bảng giá 8 mã cổ phiếu trong 1 lần gọi
    try:
        symbols = list(TARGETS.keys())
        board = Vnstock().stock(symbol='HPG', source='VCI').trading.price_board(symbols_list=symbols)
        for sym in symbols:
            row = board[board['listing']['symbol'] == sym]
            if not row.empty:
                gia_khop = float(row['match']['match_price'].values[0] or 0)
                gia_tc = float(row['listing']['ref_price'].values[0] or 0)
                gia = gia_khop if gia_khop > 0 else gia_tc
                # Quy đổi từ đồng sang nghìn đồng (VD: 14500 -> 14.5)
                stocks_price[sym] = gia / 1000.0 if gia > 500 else gia
    except Exception as e:
        error_log += f"CP: {str(e)[:40]}"

    # Đánh giá VN-Index
    min_vni, max_vni = VNINDEX_RANGE
    if vni == 0:
        vni_info = {"score": "N/A", "status": f"Lỗi dữ liệu ({error_log})", "in_range": False}
    elif min_vni <= vni <= max_vni:
        vni_info = {"score": f"{vni:,.2f}", "status": f"✅ NẰM TRONG VÙNG MỤC TIÊU ({min_vni} - {max_vni})", "in_range": True}
    else:
        diff_vni = f"Thấp hơn {min_vni - vni:.2f}đ" if vni < min_vni else f"Cao hơn {vni - max_vni:.2f}đ"
        vni_info = {"score": f"{vni:,.2f}", "status": f"⚠️ Ngoài vùng mục tiêu ({diff_vni})", "in_range": False}

    # Đánh giá từng mã cổ phiếu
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

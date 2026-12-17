import datetime
import json
import os
import subprocess
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import yfinance as yf
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# =========================================================
# CONFIGURATION
# =========================================================
PRIVACY_STATUS = os.environ.get("YT_PRIVACY", "unlisted")  # "unlisted", "private", or "public"
UPLOAD_SLOT = os.environ.get("UPLOAD_SLOT", "evening")     # "morning", "midday", or "evening"
OUT_DIR = "build_output"
STATE_FILE = "episode_index.json"
os.makedirs(OUT_DIR, exist_ok=True)

INDICES = {
    "Nifty 50": "^NSEI",
    "Sensex": "^BSESN",
    "Nifty Bank": "^NSEBANK",
}

STOCKS = [
    ("Reliance", "RELIANCE.NS"), ("TCS", "TCS.NS"), ("HDFC Bank", "HDFCBANK.NS"),
    ("Infosys", "INFY.NS"), ("ICICI Bank", "ICICIBANK.NS"), ("SBI", "SBIN.NS"),
    ("Bharti Airtel", "BHARTIARTL.NS"), ("ITC", "ITC.NS"), ("L&T", "LT.NS"),
    ("Kotak Bank", "KOTAKBANK.NS"), ("Axis Bank", "AXISBANK.NS"), ("HUL", "HINDUNILVR.NS"),
    ("Maruti", "MARUTI.NS"), ("Sun Pharma", "SUNPHARMA.NS"), ("Bajaj Finance", "BAJFINANCE.NS"),
    ("NTPC", "NTPC.NS"), ("Power Grid", "POWERGRID.NS"), ("M&M", "M&M.NS"),
    ("Titan", "TITAN.NS"), ("Wipro", "WIPRO.NS"), ("HCL Tech", "HCLTECH.NS"),
    ("Adani Ports", "ADANIPORTS.NS"), ("ONGC", "ONGC.NS"), ("Coal India", "COALINDIA.NS"),
    ("JSW Steel", "JSWSTEEL.NS"), ("Tata Steel", "TATASTEEL.NS"), ("IndusInd Bank", "INDUSINDBK.NS"),
]

# Deep topic-wise curriculum paired with present market conditions
TOPICS = [
    {
        "title": "History of Foreign & Indian Stock Markets (From Amsterdam to NSE)",
        "hashtags": "#StockMarketHistory #IndianStockMarket #Nifty50 #Sensex #FinanceIndia",
        "chapters": [
            ("Where Global Markets Began", "In 1602, the Dutch East India Company issued the first publicly traded shares in Amsterdam so investors could share profits from global trade without funding an entire ship alone."),
            ("Wall Street & Global Benchmarks", "In 1792, 24 brokers signed the Buttonwood Agreement in New York, forming the roots of the NYSE. Today, the S&P 500 and Dow Jones still set the morning mood for Indian equities."),
            ("Birth of BSE & NSE in India", "Indian share trading started under a Mumbai banyan tree in the 1850s, becoming the Bombay Stock Exchange in 1875. NSE arrived in 1994 with electronic screens, replacing paper slips with fast digital execution."),
            ("What History Teaches Today", "From the 2008 global crash to the 2020 recovery, sharp falls happen during fear spikes, while long-term trends follow corporate earnings and liquidity."),
        ],
    },
    {
        "title": "How to Trade & Use a Stock Broker Safely in India",
        "hashtags": "#HowToTrade #DematAccount #StockBroker #TradingIndia #BeginnersGuide",
        "chapters": [
            ("Role of a SEBI-Registered Broker", "You cannot buy shares directly from NSE or BSE. Your broker links your bank account and Demat account to the exchange and routes every buy or sell order electronically."),
            ("Market Order vs Limit Order", "A Market Order executes immediately at the best available price, which can cause slippage in volatile stocks. A Limit Order executes only at your chosen price or better."),
            ("Stop-Loss & Risk Management", "Professionals decide their exit before entering. A stop-loss order automatically caps downside risk so one bad trade never damages your entire capital."),
            ("Delivery (CNC) vs Intraday (MIS)", "CNC holds shares in your Demat account for the long term. MIS offers same-day margin but requires squaring off before the broker auto-square-off window near market close."),
            ("Hidden Trading Charges", "Even with zero brokerage on delivery, STT, GST, exchange transaction fees, and stamp duty apply. Always calculate net profit after charges."),
        ],
    },
    {
        "title": "FII, DII & Promoters: Who Actually Moves the Market?",
        "hashtags": "#FIIDII #PromoterHolding #SmartMoney #StockMarketIndia #NSE",
        "chapters": [
            ("Foreign Institutional Investors (FIIs)", "FIIs are global hedge funds, pension funds, and sovereign funds. Rising US bond yields or a stronger dollar often trigger FII outflows from Indian large-caps."),
            ("Domestic Institutional Investors (DIIs)", "DIIs include Indian mutual funds, LIC, and domestic banks. Consistent monthly SIP flows allow DIIs to buy dips and balance out foreign selling."),
            ("Reading Daily FII & DII Net Data", "NSE publishes gross buy, gross sell, and net flows every evening. When both FIIs and DIIs buy together, rallies tend to have stronger breadth."),
            ("Why Promoter Holding Matters", "Promoters are the founders and controlling owners. Rising promoter stake signals confidence, while high promoter pledging means shares are mortgaged for loans, raising risk during corrections."),
        ],
    },
    {
        "title": "How Bulk & Block Deals Work + What the Market Depends On",
        "hashtags": "#BulkDeals #BlockDeals #MacroEconomics #InvestingIndia #Nifty50",
        "chapters": [
            ("Bulk Deals vs Block Deals", "A Bulk Deal occurs during normal market hours when more than 0.5 percent of a company's shares trade. A Block Deal uses a dedicated window for huge institutional orders without spiking open-market prices."),
            ("How Big Deals Are Reported", "After 3:30 PM, exchanges disclose buyer name, seller name, quantity, and execution price. Retail investors use this data to spot institutional accumulation or exits."),
            ("Short-Term Market Drivers", "Day-to-day prices react to global liquidity, US Fed and RBI interest rate signals, crude oil prices, and USD-INR movement."),
            ("Long-Term Wealth Driver", "Over 3 to 10 years, noise fades and stock prices strictly track earnings growth, return on equity, and clean balance sheets."),
        ],
    },
]


def load_font(size):
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap_text(draw, text, font, max_width):
    words, lines, current = text.split(), [], ""
    for w in words:
        test = (current + " " + w).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f).get("next_idx", 0) % len(TOPICS)
    return 0


def save_state(idx):
    with open(STATE_FILE, "w") as f:
        json.dump({"next_idx": idx}, f, indent=2)


# =========================================================
# 1. FETCH PRESENT MARKET CONDITION
# =========================================================
def fetch_market_data():
    data = {}
    for name, ticker in {**INDICES, **dict(STOCKS)}.items():
        try:
            df = yf.Ticker(ticker).history(period="5d")
            if len(df) >= 2:
                prev_close = float(df["Close"].iloc[-2])
                close = float(df["Close"].iloc[-1])
                pct = ((close - prev_close) / prev_close) * 100
                data[name] = {
                    "ticker": ticker,
                    "close": round(close, 2),
                    "pct": round(pct, 2),
                    "history": df["Close"].tolist(),
                }
        except Exception as e:
            print(f"Skipping {name}: {e}")
    return data


# =========================================================
# 2. SLIDE GENERATORS
# =========================================================
def make_short_slide(data, topic, slot_label, out_img):
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), (11, 17, 32))
    draw = ImageDraw.Draw(img)

    badge_f = load_font(34)
    title_f = load_font(56)
    row_f = load_font(42)
    body_f = load_font(38)
    small_f = load_font(28)

    today = datetime.date.today().strftime("%d %b %Y")
    draw.rounded_rectangle([(70, 90), (620, 155)], radius=16, fill=(16, 185, 129))
    draw.text((95, 104), f"{slot_label} • {today}", fill=(11, 17, 32), font=badge_f)

    y = 205
    for idx_name in INDICES:
        if idx_name in data:
            it = data[idx_name]
            color = (34, 197, 94) if it["pct"] >= 0 else (239, 68, 68)
            sign = "+" if it["pct"] >= 0 else ""
            draw.rounded_rectangle([(70, y), (W - 70, y + 125)], radius=20, fill=(30, 41, 59))
            draw.text((105, y + 22), idx_name, fill=(241, 245, 249), font=row_f)
            draw.text((105, y + 72), f"₹{it['close']:,.2f}", fill=(203, 213, 225), font=small_f)
            draw.text((W - 310, y + 40), f"{sign}{it['pct']:.2f}%", fill=color, font=title_f)
            y += 148

    stocks_only = {k: v for k, v in data.items() if k not in INDICES}
    top_g = sorted(stocks_only.items(), key=lambda x: x[1]["pct"], reverse=True)[:2]
    top_l = sorted(stocks_only.items(), key=lambda x: x[1]["pct"])[:2]

    y += 20
    draw.text((70, y), "TOP MOVERS RIGHT NOW", fill=(248, 250, 252), font=badge_f)
    y += 55
    for name, it in top_g:
        draw.text((90, y), f"▲ {name}: +{it['pct']:.2f}%", fill=(34, 197, 94), font=row_f)
        y += 58
    for name, it in top_l:
        draw.text((90, y), f"▼ {name}: {it['pct']:.2f}%", fill=(239, 68, 68), font=row_f)
        y += 58

    y += 35
    draw.line([(70, y), (W - 70, y)], fill=(51, 65, 85), width=4)
    y += 45
    draw.text((70, y), "TODAY'S DEEP CONCEPT:", fill=(16, 185, 129), font=badge_f)
    y += 55
    for line in wrap_text(draw, topic["title"], body_f, W - 140):
        draw.text((70, y), line, fill=(241, 245, 249), font=body_f)
        y += 54

    draw.text((70, H - 145), "Full episode drops at 4:30 PM IST", fill=(16, 185, 129), font=body_f)
    draw.text((70, H - 90), "Educational only • Not SEBI investment advice", fill=(148, 163, 184), font=small_f)
    img.save(out_img)


def make_chart_slide(name, item, out_img):
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor="#0b1120")
    ax = fig.add_axes([0.08, 0.16, 0.86, 0.62], facecolor="#1e293b")
    hist = item["history"]
    color = "#22c55e" if item["pct"] >= 0 else "#ef4444"
    ax.plot(range(len(hist)), hist, color=color, linewidth=4, marker="o", markersize=8)
    ax.fill_between(range(len(hist)), hist, min(hist) * 0.995, color=color, alpha=0.18)
    ax.set_title(f"{name} ({item['ticker']}) — Present 5-Day Trend", color="#f8fafc", fontsize=22, pad=18, fontweight="bold")
    ax.tick_params(colors="#cbd5e1", labelsize=12)
    ax.grid(color="#334155", linestyle="--", linewidth=0.8)
    sign = "+" if item["pct"] >= 0 else ""
    fig.text(0.08, 0.88, f"Close: ₹{item['close']:,.2f}   |   Move: {sign}{item['pct']:.2f}%", color=color, fontsize=22, fontweight="bold")
    fig.text(0.08, 0.04, "Present Market Condition • Educational Only, Not SEBI Advice", color="#94a3b8", fontsize=12)
    fig.savefig(out_img, facecolor="#0b1120")
    plt.close(fig)


def make_topic_slide(ep_title, heading, body, idx, total, out_img):
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (11, 17, 32))
    draw = ImageDraw.Draw(img)

    top_f = load_font(24)
    head_f = load_font(44)
    body_f = load_font(32)
    foot_f = load_font(20)

    draw.text((70, 48), ep_title[:75], fill=(16, 185, 129), font=top_f)
    draw.text((W - 210, 48), f"Part {idx}/{total}", fill=(148, 163, 184), font=top_f)
    draw.line([(70, 92), (W - 70, 92)], fill=(51, 65, 85), width=3)

    draw.text((70, 140), heading, fill=(248, 250, 252), font=head_f)
    y = 235
    for line in wrap_text(draw, body, body_f, W - 140):
        draw.text((70, y), line, fill=(203, 213, 225), font=body_f)
        y += 52

    draw.text((70, H - 55), "Deep Concept Series • Educational Purposes Only (Not SEBI Advice)", fill=(148, 163, 184), font=foot_f)
    img.save(out_img)


# =========================================================
# 3. VIDEO BUILDERS
# =========================================================
def render_segment(img_path, text, out_mp4, max_sec=None):
    aud_path = out_mp4.replace(".mp4", ".mp3")
    gTTS(text=text, lang="en", tld="co.in").save(aud_path)
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", img_path, "-i", aud_path,
        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
    ]
    if max_sec:
        cmd += ["-t", str(max_sec)]
    cmd.append(out_mp4)
    subprocess.run(cmd, check=True)


def build_short(data, topic, slot_label):
    img_p = os.path.join(OUT_DIR, "short.png")
    vid_p = os.path.join(OUT_DIR, "short.mp4")
    make_short_slide(data, topic, slot_label, img_p)

    nifty = data.get("Nifty 50", {"pct": 0})
    sensex = data.get("Sensex", {"pct": 0})
    script = (
        f"Market pulse update. Nifty 50 moved {nifty['pct']:+.2f} percent and Sensex moved {sensex['pct']:+.2f} percent. "
        f"Today's deep lesson covers {topic['title']}. Watch the full breakdown on our channel."
    )
    render_segment(img_p, script, vid_p, max_sec=28)
    return vid_p


def build_long_video(data, topic):
    segments = []
    # Part 1: Present market condition (Nifty, Sensex, Bank Nifty)
    for idx_name in INDICES:
        if idx_name in data:
            it = data[idx_name]
            img_p = os.path.join(OUT_DIR, f"idx_{idx_name.replace(' ', '_')}.png")
            seg_p = os.path.join(OUT_DIR, f"idx_{idx_name.replace(' ', '_')}.mp4")
            make_chart_slide(idx_name, it, img_p)
            narration = f"Let's check present market condition. {idx_name} closed at {it['close']:,.2f}, moving {it['pct']:+.2f} percent."
            render_segment(img_p, narration, seg_p)
            segments.append(seg_p)

    # Part 2: Deep topic-wise lesson
    total = len(topic["chapters"])
    for i, (heading, body) in enumerate(topic["chapters"], start=1):
        img_p = os.path.join(OUT_DIR, f"chap_{i}.png")
        seg_p = os.path.join(OUT_DIR, f"chap_{i}.mp4")
        make_topic_slide(topic["title"], heading, body, i, total, img_p)
        render_segment(img_p, f"{heading}. {body}", seg_p)
        segments.append(seg_p)

    list_file = os.path.join(OUT_DIR, "concat.txt")
    with open(list_file, "w") as f:
        for p in segments:
            f.write(f"file '{os.path.abspath(p)}'\n")

    out_vid = os.path.join(OUT_DIR, "long_episode.mp4")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy", out_vid], check=True)
    return out_vid


# =========================================================
# 4. UPLOAD TO YOUTUBE
# =========================================================
def get_youtube_client():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def upload_video(youtube, file_path, title, description, tags):
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": tags,
            "categoryId": "27",  # Education
        },
        "status": {
            "privacyStatus": PRIVACY_STATUS,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(file_path, chunksize=5 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = req.next_chunk()
        if status:
            print(f"Uploading {os.path.basename(file_path)}: {int(status.progress() * 100)}%")
    print(f"Uploaded! Video ID: {response['id']}")


def main():
    today = datetime.date.today().strftime("%d %b %Y")
    idx = load_state()
    topic = TOPICS[idx]
    data = fetch_market_data()
    tags = [t.lstrip("#") for t in topic["hashtags"].split()] + ["Nifty 50", "Sensex", "FII DII", "Stock Market Today"]
    disclaimer = "\n\nDisclaimer: For educational and informational purposes only. Not SEBI-registered investment advice."

    yt = get_youtube_client()

    if UPLOAD_SLOT == "morning":
        short_vid = build_short(data, topic, "MORNING MARKET PULSE")
        upload_video(yt, short_vid, f"Pre-Market Pulse ({today}) | {topic['title'][:50]} #Shorts", f"Present market mood + today's concept.\n\n{topic['hashtags']} #Shorts{disclaimer}", tags + ["Shorts"])
    elif UPLOAD_SLOT == "midday":
        short_vid = build_short(data, topic, "MID-DAY MARKET PULSE")
        upload_video(yt, short_vid, f"Mid-Day Movers ({today}) | Nifty & Sensex #Shorts", f"Live mid-day movers snapshot.\n\n{topic['hashtags']} #Shorts{disclaimer}", tags + ["Shorts"])
    else:
        # Evening: Upload both recap Short and full Deep-Dive Long Video, then advance topic index
        short_vid = build_short(data, topic, "MARKET CLOSE RECAP")
        long_vid = build_long_video(data, topic)
        upload_video(yt, short_vid, f"Market Close ({today}) | {topic['title'][:50]} #Shorts", f"Closing market pulse + today's deep dive.\n\n{topic['hashtags']} #Shorts{disclaimer}", tags + ["Shorts"])
        upload_video(yt, long_vid, f"{today} Market Condition + {topic['title']}", f"Today's live Nifty/Sensex trend combined with a deep lesson on: {topic['title']}.\n\n{topic['hashtags']}{disclaimer}", tags)
        save_state((idx + 1) % len(TOPICS))


if __name__ == "__main__":
    main()

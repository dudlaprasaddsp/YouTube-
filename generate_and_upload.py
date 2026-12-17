import datetime
import json
import os
import subprocess
import time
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

# ==========================================
# CONFIGURATION
# ==========================================
PRIVACY_STATUS = os.environ.get("YT_PRIVACY", "unlisted")  # "unlisted", "private", or "public"
OUT_DIR = "build_output"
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
    ("Maruti", "MARUTI.NS"), ("Tata Motors", "TATAMOTORS.NS"), ("Sun Pharma", "SUNPHARMA.NS"),
    ("Bajaj Finance", "BAJFINANCE.NS"), ("NTPC", "NTPC.NS"), ("Power Grid", "POWERGRID.NS"),
    ("M&M", "M&M.NS"), ("Titan", "TITAN.NS"), ("Wipro", "WIPRO.NS"),
    ("HCL Tech", "HCLTECH.NS"), ("Adani Ports", "ADANIPORTS.NS"), ("ONGC", "ONGC.NS"),
    ("Coal India", "COALINDIA.NS"), ("JSW Steel", "JSWSTEEL.NS"), ("Tata Steel", "TATASTEEL.NS"),
    ("IndusInd Bank", "INDUSINDBK.NS"), ("Bajaj Auto", "BAJAJ-AUTO.NS"), ("Hero Moto", "HEROMOTOCO.NS"),
]


def load_font(size):
    for path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


# ==========================================
# 1. FETCH NSE/BSE DATA
# ==========================================
def fetch_market_data():
    all_items = {}
    for name, ticker in {**INDICES, **dict(STOCKS)}.items():
        try:
            df = yf.Ticker(ticker).history(period="5d")
            if len(df) >= 2:
                prev_close = float(df["Close"].iloc[-2])
                close = float(df["Close"].iloc[-1])
                pct = ((close - prev_close) / prev_close) * 100
                all_items[name] = {
                    "ticker": ticker,
                    "close": round(close, 2),
                    "pct": round(pct, 2),
                    "volume": int(df["Volume"].iloc[-1]) if "Volume" in df else 0,
                    "history": df["Close"].tolist(),
                }
        except Exception as e:
            print(f"Skipping {name}: {e}")
    return all_items


def build_trending_hashtags(data, is_short=False):
    # Pick top 3 movers by absolute % change for dynamic trending tags
    stocks_only = {k: v for k, v in data.items() if k not in INDICES}
    top_movers = sorted(stocks_only.items(), key=lambda x: abs(x[1]["pct"]), reverse=True)[:3]
    mover_tags = [f"#{name.replace(' ', '').replace('&', '')}" for name, _ in top_movers]

    base_tags = ["#Nifty50", "#Sensex", "#IndianStockMarket", "#NSE", "#BSE", "#StockMarketIndia"]
    if is_short:
        base_tags.insert(0, "#Shorts")
    all_tags = base_tags + mover_tags
    # YouTube tags field (comma-separated, max 500 chars total)
    keywords = [t.lstrip("#") for t in all_tags] + ["Bank Nifty", "Stock Market Today", "Market Recap"]
    return " ".join(all_tags), keywords


# ==========================================
# 2. GENERATE CHARTS & SLIDES
# ==========================================
def make_short_slide(data, out_img):
    """Creates a crisp 1080x1920 vertical frame for the 15-30 sec YouTube Short."""
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), (11, 17, 32))
    draw = ImageDraw.Draw(img)

    title_f = load_font(62)
    sub_f = load_font(40)
    row_f = load_font(44)
    small_f = load_font(30)

    today = datetime.date.today().strftime("%d %b %Y")
    draw.text((70, 90), "INDIAN MARKET PULSE", fill=(16, 185, 129), font=title_f)
    draw.text((70, 175), f"Daily Recap • {today}", fill=(148, 163, 184), font=sub_f)
    draw.line([(70, 245), (W - 70, 245)], fill=(51, 65, 85), width=4)

    y = 300
    for idx_name in INDICES:
        if idx_name in data:
            item = data[idx_name]
            color = (34, 197, 94) if item["pct"] >= 0 else (239, 68, 68)
            sign = "+" if item["pct"] >= 0 else ""
            draw.rounded_rectangle([(70, y), (W - 70, y + 145)], radius=22, fill=(30, 41, 59))
            draw.text((110, y + 28), idx_name, fill=(241, 245, 249), font=row_f)
            draw.text((110, y + 84), f"₹{item['close']:,.2f}", fill=(203, 213, 225), font=small_f)
            draw.text((W - 330, y + 48), f"{sign}{item['pct']:.2f}%", fill=color, font=title_f)
            y += 175

    # Top 3 gainers & Top 3 losers
    stocks_only = {k: v for k, v in data.items() if k not in INDICES}
    gainers = sorted(stocks_only.items(), key=lambda x: x[1]["pct"], reverse=True)[:3]
    losers = sorted(stocks_only.items(), key=lambda x: x[1]["pct"])[:3]

    y += 30
    draw.text((70, y), "TOP GAINERS", fill=(34, 197, 94), font=sub_f)
    y += 60
    for name, item in gainers:
        draw.text((90, y), f"{name}:  +{item['pct']:.2f}%", fill=(241, 245, 249), font=row_f)
        y += 68

    y += 40
    draw.text((70, y), "TOP LOSERS", fill=(239, 68, 68), font=sub_f)
    y += 60
    for name, item in losers:
        draw.text((90, y), f"{name}:  {item['pct']:.2f}%", fill=(241, 245, 249), font=row_f)
        y += 68

    draw.text((70, H - 150), "For educational purposes only. Not SEBI advice.", fill=(148, 163, 184), font=small_f)
    img.save(out_img)


def make_stock_chart_slide(name, item, slide_idx, total, out_img):
    """Creates a 1280x720 slide with a 5-day price chart for the 20+ min recap video."""
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor="#0b1120")
    ax = fig.add_axes([0.08, 0.16, 0.86, 0.62], facecolor="#1e293b")

    hist = item["history"]
    color = "#22c55e" if item["pct"] >= 0 else "#ef4444"
    ax.plot(range(len(hist)), hist, color=color, linewidth=4, marker="o", markersize=8)
    ax.fill_between(range(len(hist)), hist, min(hist) * 0.995, color=color, alpha=0.18)
    ax.set_title(f"{name} ({item['ticker']}) — 5-Day Trend", color="#f8fafc", fontsize=22, pad=18, fontweight="bold")
    ax.tick_params(colors="#cbd5e1", labelsize=12)
    ax.grid(color="#334155", linestyle="--", linewidth=0.8)

    sign = "+" if item["pct"] >= 0 else ""
    fig.text(
        0.08, 0.88,
        f"Close: ₹{item['close']:,.2f}   |   Change: {sign}{item['pct']:.2f}%   |   Slide {slide_idx}/{total}",
        color=color, fontsize=20, fontweight="bold"
    )
    fig.text(
        0.08, 0.04,
        "Educational Data Recap • Not SEBI-registered investment advice",
        color="#94a3b8", fontsize=12
    )
    fig.savefig(out_img, facecolor="#0b1120")
    plt.close(fig)


# ==========================================
# 3. BUILD SHORT (15–30s) & LONG (20+ min)
# ==========================================
def build_short_video(data):
    img_path = os.path.join(OUT_DIR, "short_slide.png")
    audio_path = os.path.join(OUT_DIR, "short_audio.mp3")
    video_path = os.path.join(OUT_DIR, "short_video.mp4")

    make_short_slide(data, img_path)

    nifty = data.get("Nifty 50", {"pct": 0})
    sensex = data.get("Sensex", {"pct": 0})
    script = (
        f"Here is your quick Indian stock market update. "
        f"Nifty 50 moved {nifty['pct']:+.2f} percent today, and Sensex moved {sensex['pct']:+.2f} percent. "
        f"Check the full daily breakdown on our channel. This is for educational purposes only."
    )
    gTTS(text=script, lang="en", tld="co.in").save(audio_path)

    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", img_path, "-i", audio_path,
        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        "-t", "28",  # Cap cleanly inside 15-30 sec window
        video_path
    ]
    subprocess.run(cmd, check=True)
    return video_path


def build_long_video(data, target_minutes=21):
    """Creates a 20+ minute chaptered video by giving each stock/index ~40 seconds."""
    slides = list(data.items())
    if not slides:
        raise ValueError("No stock data fetched.")

    # Calculate per-slide duration so total exceeds target_minutes (e.g., 21+ min)
    total_seconds = target_minutes * 60
    per_slide_sec = max(40, int(total_seconds / len(slides)) + 1)

    concat_lines = []
    for i, (name, item) in enumerate(slides, start=1):
        img_path = os.path.join(OUT_DIR, f"long_{i:02d}.png")
        make_stock_chart_slide(name, item, i, len(slides), img_path)
        concat_lines.append(f"file '{os.path.abspath(img_path)}'")
        concat_lines.append(f"duration {per_slide_sec}")

    # Repeat last image path per ffmpeg concat demuxer requirement
    last_img = os.path.abspath(os.path.join(OUT_DIR, f"long_{len(slides):02d}.png"))
    concat_lines.append(f"file '{last_img}'")

    list_file = os.path.join(OUT_DIR, "slides.txt")
    with open(list_file, "w") as f:
        f.write("\n".join(concat_lines))

    intro_audio = os.path.join(OUT_DIR, "long_intro.mp3")
    gTTS(
        text="Welcome to the complete Indian stock market data recap covering Nifty 50, Sensex, Bank Nifty, and top NSE stocks. For educational purposes only.",
        lang="en", tld="co.in"
    ).save(intro_audio)

    video_path = os.path.join(OUT_DIR, "long_video.mp4")
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file,
        "-i", intro_audio,
        "-c:v", "libx264", "-r", "2", "-pix_fmt", "yuv420p",  # 2 fps keeps file small & fast in GitHub Actions
        "-c:a", "aac", "-b:a", "96k",
        video_path
    ]
    subprocess.run(cmd, check=True)
    return video_path


# ==========================================
# 4. UPLOAD TO YOUTUBE DATA API V3
# ==========================================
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


def upload_video(youtube, file_path, title, description, tags, privacy=PRIVACY_STATUS):
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": tags,
            "categoryId": "25",  # News & Politics (or "27" Education)
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(file_path, chunksize=5 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Upload progress ({os.path.basename(file_path)}): {int(status.progress() * 100)}%")
    print(f"Uploaded successfully! Video ID: {response['id']}")
    return response["id"]


def main():
    today = datetime.date.today().strftime("%d %b %Y")
    print("Fetching NSE/BSE market data...")
    data = fetch_market_data()

    short_path = build_short_video(data)
    long_path = build_long_video(data, target_minutes=21)

    short_hashtags, short_tags = build_trending_hashtags(data, is_short=True)
    long_hashtags, long_tags = build_trending_hashtags(data, is_short=False)

    disclaimer = "\n\nDisclaimer: For educational and informational purposes only. Not SEBI-registered investment advice."
    youtube = get_youtube_client()

    # Upload 15-30 sec Short
    upload_video(
        youtube,
        short_path,
        title=f"Indian Stock Market Today ({today}) #Shorts #Nifty50",
        description=f"Quick 25-second recap of Nifty 50, Sensex, and today's top movers.\n\n{short_hashtags}{disclaimer}",
        tags=short_tags,
    )

    # Upload 20+ min Long-form Video
    upload_video(
        youtube,
        long_path,
        title=f"Full NSE & BSE Stock Market Data Recap ({today}) | 20+ Min Deep Dive",
        description=f"Complete 5-day chart breakdown of Nifty 50, Sensex, Bank Nifty, and top NSE stocks.\n\n{long_hashtags}{disclaimer}",
        tags=long_tags,
    )


if __name__ == "__main__":
    main()

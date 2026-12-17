import asyncio
import datetime
import json
import os
import subprocess
import textwrap
from pathlib import Path

import edge_tts
import yfinance as yf
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import Image, ImageDraw, ImageFont

# ---------------- CONFIG ----------------
OUT_DIR = Path("build_output")
OUT_DIR.mkdir(exist_ok=True)
INDEX_FILE = Path("episode_index.json")

# Original voice reference file (upload my_voice.wav to the root of your repo)
REF_VOICE_PATH = Path("my_voice.wav")
_tts_model = None

# Fallback Indian English neural voice if my_voice.wav is not uploaded yet
VOICE = os.environ.get("TTS_VOICE", "en-IN-PrabhatNeural").strip()
VOICE_RATE = os.environ.get("TTS_RATE", "-5%").strip()

RUN_SLOT = os.environ.get("RUN_SLOT", "evening").strip().lower()
YT_PRIVACY = os.environ.get("YT_PRIVACY", "public").strip().lower()

# Colors (Dark finance theme)
BG_COLOR = (13, 17, 23)
CARD_BG = (22, 27, 34)
ACCENT = (0, 212, 170)
ACCENT_BLUE = (88, 166, 255)
TEXT_WHITE = (240, 246, 252)
TEXT_MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)

# ---------------- EPISODE TOPICS ----------------
TOPICS = [
    {
        "title": "Past to Present: How Trading Moved from Floors to AI",
        "hashtags": "#StockMarketHistory #AlgoTrading #IndianStockMarket #NSE",
        "chapters": [
            {
                "heading": "Early Tape & Floor Era (1900s–1960s)",
                "bullets": [
                    "Paper certificates, ticker tapes & physical trading rings",
                    "Birth of tape reading and classical speculation",
                    "Key books: Reminiscences of a Stock Operator & Security Analysis",
                ],
                "speech": (
                    "First, the early tape and floor era, from the nineteen hundreds to the nineteen sixties. "
                    "Stocks traded as physical paper certificates, and prices arrived on printed ticker tapes. "
                    "This era gave birth to tape reading and the foundations of value investing, captured in "
                    "classic books like Edwin Lefevre's Reminiscences of a Stock Operator and Benjamin Graham's Security Analysis."
                ),
            },
            {
                "heading": "Institutional & Electronic Shift (1970s–2010s)",
                "bullets": [
                    "Rise of mutual funds, index funds & chart analysis",
                    "Screen-based trading replaced physical floors",
                    "Key books: One Up On Wall Street & Market Wizards",
                ],
                "speech": (
                    "Second, the institutional and electronic shift. From the nineteen seventies onward, "
                    "mutual funds and index funds grew rapidly. By the two thousands, screen-based online brokers "
                    "opened intraday, swing, and derivatives trading to everyday investors. Defining books from "
                    "these decades include Peter Lynch's One Up On Wall Street and Jack Schwager's Market Wizards."
                ),
            },
            {
                "heading": "Modern Algorithmic & AI Era (2020s–Present)",
                "bullets": [
                    "High-frequency trading & instant digital settlements",
                    "Quant models track liquidity, volume & real-time flows",
                    "Key books: The Man Who Solved the Market & The Psychology of Money",
                ],
                "speech": (
                    "Third, the modern algorithmic and AI era. Today, quantitative models and high-frequency "
                    "algorithms process market data in microseconds. For individual investors, understanding "
                    "liquidity, discipline, and compounding matters more than ever, as highlighted in "
                    "The Man Who Solved the Market and Morgan Housel's The Psychology of Money."
                ),
            },
        ],
    },
    {
        "title": "Value vs Growth vs Index Investing: Which Books & Styles?",
        "hashtags": "#ValueInvesting #IndexFunds #StockMarketBooks #FinanceIndia",
        "chapters": [
            {
                "heading": "Value & Margin of Safety",
                "bullets": [
                    "Buy strong businesses below intrinsic value",
                    "Focus on balance sheets, moats & patient holding",
                    "Authors: Benjamin Graham, Robert Hagstrom & Pat Dorsey",
                ],
                "speech": (
                    "First, value investing. Pioneered by Benjamin Graham in The Intelligent Investor, "
                    "value investing focuses on buying strong businesses below their true worth with a margin "
                    "of safety. Pat Dorsey later expanded on economic moats, showing how durable competitive "
                    "advantages protect long-term profits."
                ),
            },
            {
                "heading": "Growth & Indian Compounding",
                "bullets": [
                    "Target high-quality businesses with steady earnings growth",
                    "Look for clean governance & strong return on capital",
                    "Authors: Peter Lynch, Saurabh Mukherjea & Mohnish Pabrai",
                ],
                "speech": (
                    "Second, growth and compounding. Peter Lynch popularized investing in businesses you "
                    "understand in One Up On Wall Street. In the Indian context, Coffee Can Investing by "
                    "Saurabh Mukherjea and The Dhandho Investor by Mohnish Pabrai show how patience and "
                    "quality governance compound wealth over decades."
                ),
            },
            {
                "heading": "Passive Index Investing",
                "bullets": [
                    "Own broad market indices like Nifty 50 at low cost",
                    "Removes stock-picking bias and high fee drag",
                    "Authors: John C. Bogle & Burton G. Malkiel",
                ],
                "speech": (
                    "Third, passive index investing. John Bogle, in The Little Book of Common Sense Investing, "
                    "and Burton Malkiel, in A Random Walk Down Wall Street, showed that owning the broad market "
                    "at low cost beats most short-term stock pickers over long periods."
                ),
            },
        ],
    },
    {
        "title": "Why Trading Psychology Beats Indicators",
        "hashtags": "#TradingPsychology #RiskManagement #SwingTrading #NSE",
        "chapters": [
            {
                "heading": "Technical Analysis Has Limits",
                "bullets": [
                    "Charts map price, volume & trend probabilities",
                    "No indicator works in every single market regime",
                    "Key book: Technical Analysis of the Financial Markets (John Murphy)",
                ],
                "speech": (
                    "First, technical analysis has limits. John Murphy's Technical Analysis of the Financial "
                    "Markets is the classic guide to reading trends, support, resistance, and volume. "
                    "However, charts only show probabilities—no single indicator predicts every move."
                ),
            },
            {
                "heading": "Mastering Mindset & Discipline",
                "bullets": [
                    "Fear and greed cause late entries and early exits",
                    "Think in probabilities over a large series of trades",
                    "Key books: Trading in the Zone & The Psychology of Money",
                ],
                "speech": (
                    "Second, mastering mindset and discipline. In Trading in the Zone, Mark Douglas explains "
                    "why successful traders accept risk before entering and avoid emotional reactions to a single "
                    "outcome. Morgan Housel reinforces that behavior often matters more than raw intelligence in finance."
                ),
            },
            {
                "heading": "Managing Randomness & Risk",
                "bullets": [
                    "Protect capital from rare, unexpected shocks",
                    "Keep position sizes small enough to survive drawdowns",
                    "Key books: Fooled by Randomness & The Black Swan (Nassim Taleb)",
                ],
                "speech": (
                    "Third, managing randomness and risk. Nassim Nicholas Taleb, in Fooled by Randomness "
                    "and The Black Swan, reminds us that rare, unpredictable events happen more often than "
                    "models suggest. Smart position sizing ensures one surprise never wipes out your capital."
                ),
            },
        ],
    },
    {
        "title": "Dalal Street History, Behavioral Finance & Derivatives",
        "hashtags": "#DalalStreet #Derivatives #BehavioralFinance #IndianStocks",
        "chapters": [
            {
                "heading": "Cycles of Dalal Street",
                "bullets": [
                    "Markets swing between optimism, euphoria & panic",
                    "Every boom-bust cycle teaches liquidity & risk lessons",
                    "Key book: Bulls, Bears, and Other Beasts (Santosh Nair)",
                ],
                "speech": (
                    "First, cycles of Dalal Street. Santosh Nair's Bulls, Bears, and Other Beasts captures "
                    "how Indian markets evolved through historic rallies, reforms, and crashes. Studying past "
                    "cycles helps investors stay calm when greed or panic takes over headlines."
                ),
            },
            {
                "heading": "Indian Behavioral Finance",
                "bullets": [
                    "Overconfidence & herd behavior hurt retail returns",
                    "Patience and contrarian thinking create an edge",
                    "Key book: Value Investing and Behavioral Finance (Parag Parikh)",
                ],
                "speech": (
                    "Second, Indian behavioral finance. Parag Parikh showed how human biases like herd "
                    "mentality and impatience drive poor decisions in Indian equities. Recognizing your own "
                    "biases is often the fastest way to improve long-term results."
                ),
            },
            {
                "heading": "Understanding Derivatives Safely",
                "bullets": [
                    "Futures & options magnify both gains and losses",
                    "Use them for hedging, volatility & defined-risk setups",
                    "Authors: Sheldon Natenberg & Ashwani Gujral",
                ],
                "speech": (
                    "Third, understanding derivatives safely. Option Volatility and Pricing by Sheldon Natenberg "
                    "and How to Make Money Trading Derivatives by Ashwani Gujral explain how futures and options "
                    "actually work—treating them as risk-management and volatility tools rather than lottery tickets."
                ),
            },
        ],
    },
]

# ---------------- MARKET TICKERS ----------------
INDIA_KEYS = ["Nifty 50", "Sensex", "Nifty Bank"]
WORLD_KEYS = ["S&P 500", "Nasdaq", "Dow Jones", "FTSE 100", "DAX", "Nikkei 225", "Hang Seng"]
FX_KEYS = ["USD/INR", "EUR/INR", "GBP/INR", "EUR/USD", "USD/JPY", "US Dollar Index"]
CRYPTO_KEYS = ["Bitcoin", "Ethereum", "Solana", "BNB", "XRP", "Dogecoin"]

TICKERS = {
    # India
    "Nifty 50": "^NSEI",
    "Sensex": "^BSESN",
    "Nifty Bank": "^NSEBANK",
    # United States
    "S&P 500": "^GSPC",
    "Nasdaq": "^IXIC",
    "Dow Jones": "^DJI",
    # Europe & Asia
    "FTSE 100": "^FTSE",
    "DAX": "^GDAXI",
    "Nikkei 225": "^N225",
    "Hang Seng": "^HSI",
    # Foreign Exchange
    "USD/INR": "INR=X",
    "EUR/INR": "EURINR=X",
    "GBP/INR": "GBPINR=X",
    "EUR/USD": "EURUSD=X",
    "USD/JPY": "JPY=X",
    "US Dollar Index": "DX-Y.NYB",
    # Crypto (24/7 Markets)
    "Bitcoin": "BTC-USD",
    "Ethereum": "ETH-USD",
    "Solana": "SOL-USD",
    "BNB": "BNB-USD",
    "XRP": "XRP-USD",
    "Dogecoin": "DOGE-USD",
}


# ---------------- HELPERS ----------------
def get_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_voice(text, out_path):
    """Clone user's original voice from my_voice.wav on CPU (falls back to edge-tts if missing)."""
    global _tts_model
    if REF_VOICE_PATH.exists():
        import torchaudio
        from chatterbox.tts_turbo import ChatterboxTurboTTS

        if _tts_model is None:
            _tts_model = ChatterboxTurboTTS.from_pretrained(device="cpu", nano=True)

        wav = _tts_model.generate(text, audio_prompt_path=str(REF_VOICE_PATH))
        wav_path = str(out_path).replace(".mp3", ".wav")
        torchaudio.save(wav_path, wav, _tts_model.sr)
        subprocess.run(["ffmpeg", "-y", "-i", wav_path, str(out_path)], check=True)
        return

    # Fallback to edge-tts if my_voice.wav has not been uploaded yet
    async def _run():
        comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE)
        await comm.save(str(out_path))

    asyncio.run(_run())


def render_mp4(img_path, audio_path, out_mp4):
    """Combine a PNG slide and MP3 audio into an H.264/AAC MP4."""
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(img_path),
        "-i", str(audio_path),
        "-c:v", "libx264", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "128k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def concat_mp4s(mp4_list, out_mp4):
    concat_file = OUT_DIR / "concat.txt"
    with open(concat_file, "w", encoding="utf-8") as f:
        for p in mp4_list:
            f.write(f"file '{Path(p).resolve()}'\n")
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def fetch_market_snapshot():
    """Fetch latest close and % change for India, World, Forex, and Crypto."""
    snap = {}
    for name, sym in TICKERS.items():
        try:
            hist = yf.Ticker(sym).history(period="5d")
            if len(hist) >= 2:
                close = float(hist["Close"].iloc[-1])
                prev = float(hist["Close"].iloc[-2])
                pct = ((close - prev) / prev) * 100.0
                snap[name] = (close, pct)
            elif len(hist) == 1:
                close = float(hist["Close"].iloc[-1])
                snap[name] = (close, 0.0)
            else:
                snap[name] = (0.0, 0.0)
        except Exception:
            snap[name] = (0.0, 0.0)
    return snap


def load_next_topic():
    idx = 0
    if INDEX_FILE.exists():
        try:
            idx = int(json.loads(INDEX_FILE.read_text(encoding="utf-8")).get("index", 0))
        except Exception:
            idx = 0
    topic = TOPICS[idx % len(TOPICS)]
    # Advance to the next topic once per day (after the evening Full Episode)
    if RUN_SLOT == "evening":
        INDEX_FILE.write_text(json.dumps({"index": (idx + 1) % len(TOPICS)}), encoding="utf-8")
    return topic


# ---------------- SLIDE RENDERERS ----------------
def draw_topics_overview_slide(topic_title, chapter_headings, today_str, out_png):
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), BG_COLOR)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w, 10], fill=ACCENT)
    d.text((70, 50), f"GLOBAL & INDIAN MARKETS  |  {today_str}", font=get_font(22, bold=True), fill=ACCENT)
    d.text((70, 95), "Today's Topics", font=get_font(54, bold=True), fill=TEXT_WHITE)
    d.text((70, 165), topic_title, font=get_font(26), fill=TEXT_MUTED)

    y = 240
    for i, heading in enumerate(chapter_headings, start=1):
        d.rounded_rectangle([70, y, w - 70, y + 95], radius=14, fill=CARD_BG, outline=(48, 54, 61), width=2)
        d.rounded_rectangle([95, y + 20, 150, y + 75], radius=10, fill=ACCENT)
        d.text((113, y + 28), str(i), font=get_font(34, bold=True), fill=BG_COLOR)
        d.text((180, y + 28), heading, font=get_font(32, bold=True), fill=TEXT_WHITE)
        y += 120

    d.text((70, h - 45), "Educational content only — not financial advice.", font=get_font(18), fill=TEXT_MUTED)
    img.save(out_png)


def draw_market_pulse_slide(snap, today_str, out_png):
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), BG_COLOR)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w, 10], fill=ACCENT)
    d.text((70, 50), f"INDIAN MARKET SNAPSHOT  |  {today_str}", font=get_font(24, bold=True), fill=ACCENT)
    d.text((70, 95), "Key Indian Indices", font=get_font(48, bold=True), fill=TEXT_WHITE)

    y = 215
    for name in INDIA_KEYS:
        price, pct = snap.get(name, (0.0, 0.0))
        color = GREEN if pct >= 0 else RED
        sign = "+" if pct >= 0 else ""
        d.rounded_rectangle([70, y, w - 70, y + 115], radius=14, fill=CARD_BG, outline=(48, 54, 61), width=2)
        d.text((105, y + 36), name, font=get_font(34, bold=True), fill=TEXT_WHITE)
        d.text((620, y + 36), f"{price:,.2f}", font=get_font(34, bold=True), fill=TEXT_WHITE)
        d.text((920, y + 36), f"{sign}{pct:.2f}%", font=get_font(34, bold=True), fill=color)
        y += 140

    d.text((70, h - 45), "Source: Yahoo Finance (delayed/closing data) — educational only.", font=get_font(18), fill=TEXT_MUTED)
    img.save(out_png)


def draw_world_markets_slide(snap, today_str, out_png):
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), BG_COLOR)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w, 10], fill=ACCENT_BLUE)
    d.text((70, 45), f"GLOBAL MARKET CUES  |  {today_str}", font=get_font(22, bold=True), fill=ACCENT_BLUE)
    d.text((70, 85), "World Markets Snapshot", font=get_font(46, bold=True), fill=TEXT_WHITE)

    col_x = [70, 660]
    row_y_start = 180
    card_w, card_h = 550, 95
    gap_y = 20

    for i, name in enumerate(WORLD_KEYS):
        price, pct = snap.get(name, (0.0, 0.0))
        color = GREEN if pct >= 0 else RED
        sign = "+" if pct >= 0 else ""

        x = col_x[i % 2]
        y = row_y_start + (i // 2) * (card_h + gap_y)

        d.rounded_rectangle([x, y, x + card_w, y + card_h], radius=12, fill=CARD_BG, outline=(48, 54, 61), width=2)
        d.text((x + 25, y + 28), name, font=get_font(28, bold=True), fill=TEXT_WHITE)
        d.text((x + 245, y + 28), f"{price:,.0f}", font=get_font(28, bold=True), fill=TEXT_WHITE)
        d.text((x + 415, y + 28), f"{sign}{pct:.2f}%", font=get_font(28, bold=True), fill=color)

    d.text((70, h - 45), "Source: Yahoo Finance (delayed/closing data) — educational only.", font=get_font(18), fill=TEXT_MUTED)
    img.save(out_png)


def draw_forex_slide(snap, today_str, out_png):
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), BG_COLOR)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w, 10], fill=ACCENT)
    d.text((70, 45), f"FOREIGN EXCHANGE  |  {today_str}", font=get_font(22, bold=True), fill=ACCENT)
    d.text((70, 85), "Currency & Forex Snapshot", font=get_font(46, bold=True), fill=TEXT_WHITE)

    col_x = [70, 660]
    row_y_start = 185
    card_w, card_h = 550, 110
    gap_y = 28

    for i, name in enumerate(FX_KEYS):
        price, pct = snap.get(name, (0.0, 0.0))
        color = GREEN if pct >= 0 else RED
        sign = "+" if pct >= 0 else ""
        fmt_price = f"{price:,.4f}" if name == "EUR/USD" else f"{price:,.2f}"

        x = col_x[i % 2]
        y = row_y_start + (i // 2) * (card_h + gap_y)

        d.rounded_rectangle([x, y, x + card_w, y + card_h], radius=12, fill=CARD_BG, outline=(48, 54, 61), width=2)
        d.text((x + 25, y + 36), name, font=get_font(28, bold=True), fill=TEXT_WHITE)
        d.text((x + 250, y + 36), fmt_price, font=get_font(28, bold=True), fill=TEXT_WHITE)
        d.text((x + 415, y + 36), f"{sign}{pct:.2f}%", font=get_font(28, bold=True), fill=color)

    d.text((70, h - 45), "Source: Yahoo Finance FX rates — educational content only.", font=get_font(18), fill=TEXT_MUTED)
    img.save(out_png)


def draw_crypto_slide(snap, today_str, out_png):
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), BG_COLOR)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w, 10], fill=ACCENT_BLUE)
    d.text((70, 45), f"CRYPTOCURRENCY MARKETS (24/7)  |  {today_str}", font=get_font(22, bold=True), fill=ACCENT_BLUE)
    d.text((70, 85), "Crypto Pulse Snapshot", font=get_font(46, bold=True), fill=TEXT_WHITE)

    col_x = [70, 660]
    row_y_start = 185
    card_w, card_h = 550, 110
    gap_y = 28

    for i, name in enumerate(CRYPTO_KEYS):
        price, pct = snap.get(name, (0.0, 0.0))
        color = GREEN if pct >= 0 else RED
        sign = "+" if pct >= 0 else ""
        fmt_price = f"${price:,.4f}" if name in ["XRP", "Dogecoin"] else f"${price:,.2f}"

        x = col_x[i % 2]
        y = row_y_start + (i // 2) * (card_h + gap_y)

        d.rounded_rectangle([x, y, x + card_w, y + card_h], radius=12, fill=CARD_BG, outline=(48, 54, 61), width=2)
        d.text((x + 25, y + 36), name, font=get_font(28, bold=True), fill=TEXT_WHITE)
        d.text((x + 235, y + 36), fmt_price, font=get_font(28, bold=True), fill=TEXT_WHITE)
        d.text((x + 415, y + 36), f"{sign}{pct:.2f}%", font=get_font(28, bold=True), fill=color)

    d.text((70, h - 45), "Source: Yahoo Finance (delayed USD prices) — educational only.", font=get_font(18), fill=TEXT_MUTED)
    img.save(out_png)


def draw_topic_detail_slide(num, total, heading, bullets, out_png):
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), BG_COLOR)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w, 10], fill=ACCENT_BLUE)
    d.text((70, 50), f"TOPIC {num} OF {total}", font=get_font(24, bold=True), fill=ACCENT_BLUE)

    y = 100
    for line in textwrap.wrap(heading, width=36):
        d.text((70, y), line, font=get_font(48, bold=True), fill=TEXT_WHITE)
        y += 58

    card_top = max(y + 25, 220)
    d.rounded_rectangle([70, card_top, w - 70, h - 85], radius=16, fill=CARD_BG, outline=(48, 54, 61), width=2)

    by = card_top + 45
    for b in bullets:
        d.ellipse([110, by + 12, 128, by + 30], fill=ACCENT)
        for line in textwrap.wrap(b, width=48):
            d.text((150, by), line, font=get_font(30), fill=TEXT_WHITE)
            by += 44
        by += 26

    d.text((70, h - 45), "Educational content only — not financial advice.", font=get_font(18), fill=TEXT_MUTED)
    img.save(out_png)


def draw_short_slide(snap, topic, today_str, out_png):
    w, h = 1080, 1920
    img = Image.new("RGB", (w, h), BG_COLOR)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, w, 18], fill=ACCENT)
    d.text((70, 100), f"GLOBAL MARKET PULSE • {today_str}", font=get_font(30, bold=True), fill=ACCENT)

    y = 175
    for line in textwrap.wrap(topic["title"], width=22):
        d.text((70, y), line, font=get_font(56, bold=True), fill=TEXT_WHITE)
        y += 70

    highlight_items = [
        ("Nifty 50", ""),
        ("S&P 500", ""),
        ("USD/INR", "₹"),
        ("Bitcoin", "$"),
    ]
    y = max(y + 45, 420)
    for name, prefix in highlight_items:
        price, pct = snap.get(name, (0.0, 0.0))
        color = GREEN if pct >= 0 else RED
        sign = "+" if pct >= 0 else ""
        d.rounded_rectangle([70, y, w - 70, y + 165], radius=20, fill=CARD_BG, outline=(48, 54, 61), width=3)
        d.text((115, y + 28), name, font=get_font(36, bold=True), fill=TEXT_MUTED)
        d.text((115, y + 80), f"{prefix}{price:,.2f}", font=get_font(48, bold=True), fill=TEXT_WHITE)
        d.text((665, y + 68), f"{sign}{pct:.2f}%", font=get_font(46, bold=True), fill=color)
        y += 200

    y += 30
    d.text((70, y), "TODAY'S TOPICS", font=get_font(32, bold=True), fill=ACCENT_BLUE)
    y += 55
    for i, ch in enumerate(topic["chapters"], start=1):
        for line in textwrap.wrap(f"{i}. {ch['heading']}", width=34):
            d.text((70, y), line, font=get_font(34, bold=True), fill=TEXT_WHITE)
            y += 48
        y += 14

    d.text((70, h - 110), "Educational content only. Not financial advice.", font=get_font(26), fill=TEXT_MUTED)
    img.save(out_png)


# ---------------- YOUTUBE UPLOAD ----------------
def get_youtube_client():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"].strip(),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"].strip(),
        client_secret=os.environ["YT_CLIENT_SECRET"].strip(),
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def upload_video(yt, file_path, title, description, tags):
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:15],
            "categoryId": "25",
        },
        "status": {
            "privacyStatus": YT_PRIVACY,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(file_path), chunksize=-1, resumable=True, mimetype="video/mp4")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    print(f"Uploaded: {title} -> https://youtu.be/{resp['id']}")
    return resp["id"]


# ---------------- MAIN ----------------
def main():
    today = datetime.date.today().strftime("%d %b %Y")
    topic = load_next_topic()
    snap = fetch_market_snapshot()
    disclaimer = "\n\nDisclaimer: This video is for educational purposes only and is not SEBI-registered investment advice."
    tags = ["Indian Stock Market", "Nifty 50", "S&P 500", "Forex", "Crypto", "Bitcoin"]

    # 1. Build Short (always runs)
    short_png = OUT_DIR / "short.png"
    short_mp3 = OUT_DIR / "short.mp3"
    short_mp4 = OUT_DIR / "short.mp4"
    draw_short_slide(snap, topic, today, short_png)

    short_speech = (
        f"Here is your global and Indian market update for {today}. "
        f"Today's topics are: {', '.join(c['heading'] for c in topic['chapters'])}. "
    )
    for name, unit in [("Nifty 50", ""), ("S&P 500", ""), ("USD/INR", "rupees"), ("Bitcoin", "dollars")]:
        price, pct = snap.get(name, (0.0, 0.0))
        if price > 0:
            direction = "up" if pct >= 0 else "down"
            short_speech += f"{name} is at {price:,.2f} {unit}, {direction} {abs(pct):.2f} percent. "
    short_speech += "Check the full episode on our channel for complete world markets, forex, crypto, and topic breakdowns."

    make_voice(short_speech, short_mp3)
    render_mp4(short_png, short_mp3, short_mp4)

    yt = get_youtube_client()
    short_title = f"Market Pulse ({today}) | {topic['title'][:45]} #Shorts"
    upload_video(
        yt,
        short_mp4,
        short_title,
        f"India, World Markets, Forex & Crypto update.\n\n{topic['hashtags']} #Shorts{disclaimer}",
        tags + ["Shorts"],
    )

    # 2. Build Topics-First Long Episode (evening slot only)
    if RUN_SLOT == "evening":
        clips = []
        headings = [c["heading"] for c in topic["chapters"]]

        # Slide 1: Topics Overview FIRST
        overview_png = OUT_DIR / "topics_overview.png"
        overview_mp3 = OUT_DIR / "topics_overview.mp3"
        overview_mp4 = OUT_DIR / "topics_overview.mp4"
        draw_topics_overview_slide(topic["title"], headings, today, overview_png)

        overview_speech = (
            f"Welcome to your global and Indian market briefing for {today}. "
            f"Our main theme is {topic['title']}. "
            "Here are today's topics: "
            + " ".join(f"Topic {i}: {h}." for i, h in enumerate(headings, start=1))
            + " Let's first review Indian indices, world markets, forex, and crypto, and then explain each topic one by one."
        )
        make_voice(overview_speech, overview_mp3)
        render_mp4(overview_png, overview_mp3, overview_mp4)
        clips.append(overview_mp4)

        # Slide 2: Indian Indices
        pulse_png = OUT_DIR / "market_pulse.png"
        pulse_mp3 = OUT_DIR / "market_pulse.mp3"
        pulse_mp4 = OUT_DIR / "market_pulse.mp4"
        draw_market_pulse_slide(snap, today, pulse_png)

        pulse_speech = "First, here is the snapshot of major Indian indices. "
        for name in INDIA_KEYS:
            price, pct = snap.get(name, (0.0, 0.0))
            if price > 0:
                direction = "up" if pct >= 0 else "down"
                pulse_speech += f"{name} is at {price:,.0f}, {direction} {abs(pct):.2f} percent. "
        make_voice(pulse_speech, pulse_mp3)
        render_mp4(pulse_png, pulse_mp3, pulse_mp4)
        clips.append(pulse_mp4)

        # Slide 3: World Markets
        world_png = OUT_DIR / "world_markets.png"
        world_mp3 = OUT_DIR / "world_markets.mp3"
        world_mp4 = OUT_DIR / "world_markets.mp4"
        draw_world_markets_slide(snap, today, world_png)

        world_speech = "Next, global market cues. "
        for name in WORLD_KEYS:
            price, pct = snap.get(name, (0.0, 0.0))
            if price > 0:
                direction = "up" if pct >= 0 else "down"
                world_speech += f"{name} is at {price:,.0f}, {direction} {abs(pct):.2f} percent. "
        make_voice(world_speech, world_mp3)
        render_mp4(world_png, world_mp3, world_mp4)
        clips.append(world_mp4)

        # Slide 4: Foreign Exchange
        fx_png = OUT_DIR / "forex_pulse.png"
        fx_mp3 = OUT_DIR / "forex_pulse.mp3"
        fx_mp4 = OUT_DIR / "forex_pulse.mp4"
        draw_forex_slide(snap, today, fx_png)

        fx_speech = "Now for foreign exchange rates. "
        for name in FX_KEYS:
            price, pct = snap.get(name, (0.0, 0.0))
            if price > 0:
                direction = "up" if pct >= 0 else "down"
                val = f"{price:.4f}" if name == "EUR/USD" else f"{price:.2f}"
                fx_speech += f"{name} is at {val}, {direction} {abs(pct):.2f} percent. "
        make_voice(fx_speech, fx_mp3)
        render_mp4(fx_png, fx_mp3, fx_mp4)
        clips.append(fx_mp4)

        # Slide 5: Crypto Markets
        crypto_png = OUT_DIR / "crypto_pulse.png"
        crypto_mp3 = OUT_DIR / "crypto_pulse.mp3"
        crypto_mp4 = OUT_DIR / "crypto_pulse.mp4"
        draw_crypto_slide(snap, today, crypto_png)

        crypto_speech = "And checking the twenty-four seven cryptocurrency markets. "
        for name in CRYPTO_KEYS:
            price, pct = snap.get(name, (0.0, 0.0))
            if price > 0:
                direction = "up" if pct >= 0 else "down"
                val = f"{price:.4f}" if name in ["XRP", "Dogecoin"] else f"{price:,.2f}"
                crypto_speech += f"{name} is at {val} dollars, {direction} {abs(pct):.2f} percent. "
        make_voice(crypto_speech, crypto_mp3)
        render_mp4(crypto_png, crypto_mp3, crypto_mp4)
        clips.append(crypto_mp4)

        # Slides 6+: Individual Topic Explanations
        total = len(topic["chapters"])
        for i, ch in enumerate(topic["chapters"], start=1):
            c_png = OUT_DIR / f"topic_{i}.png"
            c_mp3 = OUT_DIR / f"topic_{i}.mp3"
            c_mp4 = OUT_DIR / f"topic_{i}.mp4"
            draw_topic_detail_slide(i, total, ch["heading"], ch["bullets"], c_png)
            make_voice(ch["speech"], c_mp3)
            render_mp4(c_png, c_mp3, c_mp4)
            clips.append(c_mp4)

        long_mp4 = OUT_DIR / "long_episode.mp4"
        concat_mp4s(clips, long_mp4)

        desc_lines = "\n".join(f"{i}. {h}" for i, h in enumerate(headings, start=1))
        upload_video(
            yt,
            long_mp4,
            f"{topic['title']} | Global & Indian Markets ({today})",
            f"Markets covered: India, US, Europe, Asia, Forex & Crypto.\n\nTopics covered:\n{desc_lines}\n\n{topic['hashtags']}{disclaimer}",
            tags,
        )


if __name__ == "__main__":
    main()

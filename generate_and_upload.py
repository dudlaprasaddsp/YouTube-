import os
import sys
import asyncio
import subprocess
from datetime import datetime, timezone, timedelta
import yfinance as yf
import edge_tts
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

CLIENT_ID = os.environ.get("YT_CLIENT_ID", "").strip()
CLIENT_SECRET = os.environ.get("YT_CLIENT_SECRET", "").strip()
REFRESH_TOKEN = os.environ.get("YT_REFRESH_TOKEN", "").strip()

# Realistic free English voice (closest to Brian in edge-tts)
VOICE = "en-US-BrianNeural"
AUDIO_FILE = "voiceover.mp3"
OUTPUT_VIDEO = "daily_video.mp4"

if not (CLIENT_ID and CLIENT_SECRET and REFRESH_TOKEN):
    print("ERROR: Missing YouTube OAuth secrets.")
    sys.exit(1)

def get_market_script():
    ist = timezone(timedelta(hours=5, minutes=30))
    today_str = datetime.now(ist).strftime("%d %B %Y")

    summary_parts = [
        f"Welcome to your daily stock market update for {today_str}."
    ]

    for name, ticker in [("Nifty 50", "^NSEI"), ("Sensex", "^BSESN")]:
        try:
            data = yf.Ticker(ticker).history(period="5d")
            if len(data) >= 2:
                prev_close = data["Close"].iloc[-2]
                last_price = data["Close"].iloc[-1]
                pct = ((last_price - prev_close) / prev_close) * 100
                direction = "up" if pct >= 0 else "down"
                summary_parts.append(
                    f"{name} is trading at {last_price:,.0f}, {direction} by {abs(pct):.2f} percent."
                )
        except Exception as e:
            print(f"Error fetching {name}: {e}")

    summary_parts.append(
        "Remember to focus on risk management and long-term discipline. "
        "For live market alerts, join our Telegram channel, and check out top deals at Dudla Store linked in the description. "
        "See you in the next update!"
    )
    return " ".join(summary_parts)

async def generate_voice(text):
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save(AUDIO_FILE)
    print(f"Generated {AUDIO_FILE} using {VOICE}.")

def create_video():
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=0x0f172a:s=1920x1080:r=24",
        "-i", AUDIO_FILE,
        "-c:v", "libx264", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        OUTPUT_VIDEO
    ]
    subprocess.run(cmd, check=True)
    print(f"Created {OUTPUT_VIDEO} successfully.")

def upload_to_youtube():
    creds = Credentials(
        token=None,
        refresh_token=REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        scopes=["https://www.googleapis.com/auth/youtube.upload"]
    )
    youtube = build("youtube", "v3", credentials=creds)

    ist = timezone(timedelta(hours=5, minutes=30))
    today_str = datetime.now(ist).strftime("%d %b %Y")

    body = {
        "snippet": {
            "title": f"Stock Market & Trading Update - {today_str}",
            "description": (
                "Daily market insights, Nifty & Sensex updates, investing books, and trading lessons.\n\n"
                "Shop top deals: https://dudla-2.myshopify.com\n"
                "Telegram Stock Updates: https://t.me/varastockmarketupdates\n"
                "Telegram News: https://t.me/Varanewschanel"
            ),
            "tags": ["stock market", "nifty", "sensex", "investing", "trading"],
            "categoryId": "27",
        },
        "status": {
            "privacyStatus": "unlisted",
            "selfDeclaredMadeForKids": False,
        }
    }

    media = MediaFileUpload(OUTPUT_VIDEO, chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    print(f"Uploaded successfully! Video ID: {response['id']}")

if __name__ == "__main__":
    script_text = get_market_script()
    print("Script:", script_text)
    asyncio.run(generate_voice(script_text))
    create_video()
    upload_to_youtube()

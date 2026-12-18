import os
import sys
import subprocess
from datetime import datetime, timezone, timedelta
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

CLIENT_ID = os.environ.get("YT_CLIENT_ID", "").strip()
CLIENT_SECRET = os.environ.get("YT_CLIENT_SECRET", "").strip()
REFRESH_TOKEN = os.environ.get("YT_REFRESH_TOKEN", "").strip()

AUDIO_FILE = "my_voice.wav"
OUTPUT_VIDEO = "daily_video.mp4"

if not (CLIENT_ID and CLIENT_SECRET and REFRESH_TOKEN):
    print("ERROR: Missing YouTube OAuth secrets.")
    sys.exit(1)

if not os.path.exists(AUDIO_FILE):
    print(f"ERROR: {AUDIO_FILE} not found in repo. Please upload it first.")
    sys.exit(1)

def create_video():
    # Cleans background noise, removes low rumble/hiss, and boosts volume to YouTube standard
    audio_filter = "highpass=f=80,lowpass=f=12000,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5:LRA=11"
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=0x0f172a:s=1920x1080:r=24",
        "-i", AUDIO_FILE,
        "-af", audio_filter,
        "-c:v", "libx264", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        OUTPUT_VIDEO
    ]
    subprocess.run(cmd, check=True)
    print(f"Created {OUTPUT_VIDEO} with cleaned audio successfully.")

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
                "Daily market insights, investing books, and trading lessons.\n\n"
                "Shop top deals: https://dudla-2.myshopify.com\n"
                "Telegram Stock Updates: https://t.me/varastockmarketupdates\n"
                "Telegram News: https://t.me/Varanewschanel"
            ),
            "tags": ["stock market", "nifty", "sensex", "investing", "trading"],
            "categoryId": "27",  # Education
        },
        "status": {
            "privacyStatus": "unlisted",  # Change to "public" when ready
            "selfDeclaredMadeForKids": False,
        }
    }

    media = MediaFileUpload(OUTPUT_VIDEO, chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    print(f"Uploaded successfully! Video ID: {response['id']}")

if __name__ == "__main__":
    create_video()
    upload_to_youtube()

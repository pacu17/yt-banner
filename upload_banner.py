#!/usr/bin/env python3
from datetime import datetime
import json
import os
import sys
import time
import pytz

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGE_PATH = os.path.join(BASE_DIR, "baner.png")
SCOPES = ["https://www.googleapis.com/auth/youtube"]


def wait_until_target():
    target_date = os.getenv("TARGET_DATE", "").strip()
    target_time = os.getenv("TARGET_TIME", "").strip()

    if not target_date or not target_time:
        print("Nie podano daty i godziny – wgrywanie natychmiastowe.")
        return

    tz = pytz.timezone("Europe/Warsaw")
    target_str = f"{target_date} {target_time}"

    target_dt = None
    for fmt in ("%d.%m.%y %H:%M", "%d.%m.%Y %H:%M"):
        try:
            target_naive = datetime.strptime(target_str, fmt)
            target_dt = tz.localize(target_naive)
            break
        except ValueError:
            continue

    if not target_dt:
        print(f"Błąd: Zły format daty lub godziny ('{target_str}'). Użyj: DD.MM.YY i HH:MM (np. 22.10.26 16:00)")
        sys.exit(1)

    now = datetime.now(tz)
    diff_sec = (target_dt - now).total_seconds()

    if diff_sec > 0:
        print(f"Zaplanowano na: {target_dt.strftime('%d.%m.%Y %H:%M:%S (%Z)')}")
        print(f"Oczekiwanie: {int(diff_sec)} sekund...")
        time.sleep(diff_sec)
        print("Czas minął, rozpoczynam wgrywanie...")
    else:
        print("Wyznaczony czas już minął – wgrywanie natychmiastowe.")


def get_service():
    token_raw = os.getenv("YT_TOKEN_JSON")
    if not token_raw:
        raise ValueError("Brak zmiennej środowiskowej YT_TOKEN_JSON!")

    token_info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(token_info, scopes=SCOPES)

    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    return build("youtube", "v3", credentials=creds)


def main():
    if not os.path.isfile(IMAGE_PATH):
        print(f"Błąd: brak pliku banera: {IMAGE_PATH}")
        sys.exit(1)

    wait_until_target()

    print("Łączenie z YouTube...")
    youtube = get_service()

    print(f"Wysyłanie banera: {IMAGE_PATH}")
    media = MediaFileUpload(IMAGE_PATH, mimetype="image/png", resumable=True)
    banner_res = youtube.channelBanners().insert(media_body=media).execute()
    banner_url = banner_res["url"]

    print("Pobieranie aktualnych ustawień kanału...")
    channels_res = youtube.channels().list(part="id,brandingSettings", mine=True).execute()
    channel = channels_res["items"][0]
    channel_id = channel["id"]

    branding_settings = channel.get("brandingSettings", {})
    if "image" not in branding_settings:
        branding_settings["image"] = {}
    branding_settings["image"]["bannerExternalUrl"] = banner_url

    print("Ustawianie nowego banera...")
    youtube.channels().update(
        part="brandingSettings",
        body={
            "id": channel_id,
            "brandingSettings": branding_settings,
        },
    ).execute()

    print("Gotowe! Baner został pomyślnie zaktualizowany.")


if __name__ == "__main__":
    main()

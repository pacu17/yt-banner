#!/usr/bin/env python3
from datetime import datetime
import json
import os
import sys
import pytz

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
QUEUE_FILE = os.path.join(BASE_DIR, "kolejka.json")
SCOPES = ["https://www.googleapis.com/auth/youtube"]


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
    if not os.path.isfile(QUEUE_FILE):
        print("Brak pliku kolejka.json.")
        return

    with open(QUEUE_FILE, "r", encoding="utf-8") as f:
        try:
            queue = json.load(f)
        except Exception:
            queue = []

    if not queue:
        print("Kolejka jest pusta.")
        return

    tz = pytz.timezone("Europe/Warsaw")
    now = datetime.now(tz)

    wybrane_zadanie = None
    indeks_do_usuniecia = -1

    for idx, item in enumerate(queue):
        target_iso = item.get("target_datetime")
        if not target_iso:
            wybrane_zadanie = item
            indeks_do_usuniecia = idx
            break
        
        target_dt = datetime.fromisoformat(target_iso)
        if now >= target_dt:
            wybrane_zadanie = item
            indeks_do_usuniecia = idx
            break

    if not wybrane_zadanie:
        print(f"Brak zadań do wykonania na ten moment ({now.strftime('%d.%m.%Y %H:%M:%S')}).")
        return

    filename = wybrane_zadanie["filename"]
    image_path = os.path.join(BASE_DIR, filename)

    if not os.path.isfile(image_path):
        print(f"Błąd: Nie znaleziono pliku {image_path}!")
        queue.pop(indeks_do_usuniecia)
        with open(QUEUE_FILE, "w", encoding="utf-8") as f:
            json.dump(queue, f, indent=2, ensure_ascii=False)
        return

    print(f"Wdrażanie banera: {filename}...")
    youtube = get_service()

    media = MediaFileUpload(image_path, mimetype="image/png", resumable=True)
    banner_res = youtube.channelBanners().insert(media_body=media).execute()
    banner_url = banner_res["url"]

    channels_res = youtube.channels().list(part="id,brandingSettings", mine=True).execute()
    channel = channels_res["items"][0]
    channel_id = channel["id"]

    branding_settings = channel.get("brandingSettings", {})
    if "image" not in branding_settings:
        branding_settings["image"] = {}
    branding_settings["image"]["bannerExternalUrl"] = banner_url

    youtube.channels().update(
        part="brandingSettings",
        body={
            "id": channel_id,
            "brandingSettings": branding_settings,
        },
    ).execute()

    print(f"Pomyślnie zaktualizowano baner z pliku {filename}!")

    queue.pop(indeks_do_usuniecia)
    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(queue, f, indent=2, ensure_ascii=False)

    if os.path.exists(image_path):
        os.remove(image_path)


if __name__ == "__main__":
    main()

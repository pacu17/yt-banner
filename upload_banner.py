#!/usr/bin/env python3
import json
import os
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGE_PATH = os.path.join(BASE_DIR, "baner.png")
SCOPES = ["https://www.googleapis.com/auth/youtube"]


def get_service():
    token_raw = os.getenv("YT_TOKEN_JSON")
    if not token_raw:
        raise ValueError("Brak zmiennej srodowiskowej YT_TOKEN_JSON!")

    token_info = json.loads(token_raw)
    creds = Credentials.from_authorized_user_info(token_info, scopes=SCOPES)

    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    return build("youtube", "v3", credentials=creds)


def main():
    if not os.path.isfile(IMAGE_PATH):
        print(f"Blad: brak pliku banera: {IMAGE_PATH}")
        sys.exit(1)

    print("Laczenie z YouTube...")
    youtube = get_service()

    print(f"Wysylanie banera: {IMAGE_PATH}")
    media = MediaFileUpload(IMAGE_PATH, mimetype="image/png", resumable=True)
    banner_res = youtube.channelBanners().insert(media_body=media).execute()
    banner_url = banner_res["url"]

    print("Pobieranie aktualnych ustawien kanalu...")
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

    print("Gotowe! Baner zostal pomyslnie zaktualizowany.")


if __name__ == "__main__":
    main()

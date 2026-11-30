"""Upload the generated Short to the authenticated YouTube channel.

This script is called only by a manual workflow_dispatch run after the creator
has reviewed the generated video and explicitly enabled the upload input.
"""
import json
import os
import sys

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
VIDEO_PATH = "output/short.mp4"
META_PATH = "output/meta.json"


def required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Missing required GitHub secret/environment value: {name}")
    return value


def main() -> None:
    privacy = os.environ.get("YOUTUBE_PRIVACY_STATUS", "private")
    if privacy not in {"private", "unlisted", "public"}:
        raise SystemExit("YOUTUBE_PRIVACY_STATUS must be private, unlisted, or public")

    if not os.path.isfile(VIDEO_PATH) or not os.path.isfile(META_PATH):
        raise SystemExit("Generated video or metadata file is missing")

    with open(META_PATH, encoding="utf-8") as file:
        meta = json.load(file)

    title = str(meta.get("title") or meta.get("subject") or "Short video").strip()[:100]
    description = str(meta.get("description") or "").strip()

    credentials = Credentials(
        token=None,
        refresh_token=required_env("YOUTUBE_REFRESH_TOKEN"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=required_env("YOUTUBE_CLIENT_ID"),
        client_secret=required_env("YOUTUBE_CLIENT_SECRET"),
        scopes=SCOPES,
    )
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    media = MediaFileUpload(VIDEO_PATH, mimetype="video/mp4", resumable=True)

    request = youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": title,
                "description": description,
                "categoryId": "24",
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        },
        media_body=media,
    )
    response = request.execute()
    video_id = response.get("id")
    if not video_id:
        raise SystemExit("YouTube did not return a video ID")
    print(f"Upload accepted. Video ID: {video_id}")
    print(f"Visibility: {privacy}")
    print(f"URL: https://www.youtube.com/watch?v={video_id}")


if __name__ == "__main__":
    main()

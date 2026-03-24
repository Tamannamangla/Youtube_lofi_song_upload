import os
import json
import hashlib

import httplib2
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_httplib2 import AuthorizedHttp

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

# Long uploads need a high timeout; default httplib2 times out quickly on big MP4s.
_DEFAULT_HTTP_TIMEOUT = int(os.environ.get("YOUTUBE_UPLOAD_HTTP_TIMEOUT", "7200"))
# Resumable chunks avoid single huge POST timeouts (bytes per chunk).
_UPLOAD_CHUNK_SIZE = int(os.environ.get("YOUTUBE_UPLOAD_CHUNK_BYTES", str(8 * 1024 * 1024)))
# Below this file size (MiB), use one-shot upload — avoids httplib2 "missing Location" bugs on resumable handshake.
_RESUMABLE_MIN_FILE_MB = float(os.environ.get("YOUTUBE_RESUMABLE_MIN_MB", "128"))


def _default_token_path(client_secrets_path: str) -> str:
    """Stable token file per OAuth client JSON (different channel / GCP project)."""
    base = os.path.basename(client_secrets_path) or "default"
    digest = hashlib.sha256(os.path.abspath(client_secrets_path).encode()).hexdigest()[:12]
    safe = "".join(c if c.isalnum() else "_" for c in base)[:40]
    os.makedirs("assets/oauth", exist_ok=True)
    return os.path.join("assets/oauth", f"token_{safe}_{digest}.json")


def authenticate_youtube(
    client_secrets_path: str = "client_secrets.json",
    token_path: str | None = None,
):
    """
    OAuth for YouTube upload. Caches refresh token in token_path (JSON).
    When switching channels/projects, use a different client_secrets JSON;
    each file gets its own token file automatically.
    """
    if token_path is None:
        token_path = _default_token_path(client_secrets_path)

    if not os.path.isfile(client_secrets_path):
        raise FileNotFoundError(
            f"OAuth client file not found: {client_secrets_path}. "
            "Download JSON from Google Cloud Console (Desktop app)."
        )

    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                client_secrets_path, SCOPES
            )
            creds = flow.run_local_server(port=0, prompt="consent")

        os.makedirs(os.path.dirname(token_path) or ".", exist_ok=True)
        with open(token_path, "w", encoding="utf-8") as f:
            f.write(creds.to_json())

    # Long timeout + authorized transport (fixes "The write operation timed out" on large files)
    http = httplib2.Http(timeout=_DEFAULT_HTTP_TIMEOUT)
    authed_http = AuthorizedHttp(creds, http=http)
    youtube = build("youtube", "v3", http=authed_http)
    print("✅ YouTube API authentication successful!")
    return youtube


def load_caption_data(caption_path: str = "assets/captions/video_caption.json"):
    try:
        with open(caption_path, "r", encoding="utf-8") as file:
            return json.load(file)
    except Exception as e:
        print(f"❌ Error loading caption data: {e}")
        return None


def upload_video(
    file: str = "assets/video/lofi_video.mp4",
    client_secrets_path: str | None = None,
    token_path: str | None = None,
    privacy_status: str = "public",
    caption_path: str = "assets/captions/video_caption.json",
):
    """
    Upload video to YouTube.

    client_secrets_path: Path to OAuth client JSON (default: client_secrets.json in project root).
    Use a different JSON from another GCP project / OAuth client to upload to another channel
    (sign in with the Google account that owns that channel when the browser opens).

    privacy_status: 'public' | 'unlisted' | 'private'
    """
    if client_secrets_path is None:
        client_secrets_path = os.environ.get(
            "YOUTUBE_CLIENT_SECRETS", "client_secrets.json"
        )

    try:
        caption_data = load_caption_data(caption_path)
        if caption_data is None:
            print("❌ No caption data found. Please generate captions first.")
            return None

        title = caption_data.get("title", "Default Title")
        description = caption_data.get("description", "Default Description")
        tags = caption_data.get("tags", ["default", "tags"])

        youtube = authenticate_youtube(
            client_secrets_path=client_secrets_path,
            token_path=token_path,
        )

        request_body = {
            "snippet": {
                "title": title,
                "description": description,
                "tags": tags,
                "categoryId": "10",
            },
            "status": {
                "privacyStatus": privacy_status,
                "madeForKids": False,
                "selfDeclaredMadeForKids": False,
            },
            "contentDetails": {"caption": "true"},
        }

        print(f"📥 Preparing to upload video: {file}")
        print(f"Title: {title}")
        print(f"Privacy: {privacy_status}")
        print(f"Using OAuth client file: {client_secrets_path}")

        file_size_mb = os.path.getsize(file) / (1024 * 1024)
        print(
            f"📦 File size: {file_size_mb:.1f} MB (HTTP timeout {_DEFAULT_HTTP_TIMEOUT}s)"
        )

        insert = lambda media: youtube.videos().insert(
            part="snippet,status,contentDetails",
            body=request_body,
            media_body=media,
        )

        def upload_simple() -> dict:
            """One request; reliable for smaller MP4s; needs long socket timeout (set above)."""
            print("   Mode: single-request upload (no resumable handshake).")
            media = MediaFileUpload(file, mimetype="video/mp4", resumable=False)
            return insert(media).execute()

        def upload_resumable() -> dict:
            print(
                f"   Mode: resumable upload (chunk {_UPLOAD_CHUNK_SIZE // (1024 * 1024)} MB)."
            )
            media = MediaFileUpload(
                file,
                mimetype="video/mp4",
                chunksize=_UPLOAD_CHUNK_SIZE,
                resumable=True,
            )
            request = insert(media)
            response = None
            last_progress = -1
            while response is None:
                status, response = request.next_chunk(num_retries=5)
                if status is not None:
                    p = int(status.progress() * 100)
                    if p != last_progress and (p % 5 == 0 or p == 100):
                        print(f"   Upload progress: {p}%")
                        last_progress = p
            return response

        response = None
        try:
            if file_size_mb < _RESUMABLE_MIN_FILE_MB:
                response = upload_simple()
            else:
                response = upload_resumable()
        except HttpError as e:
            print(f"❌ Error during upload: {e}")
            return None
        except Exception as e:
            err = str(e).lower()
            # Resumable first step sometimes breaks on httplib2 + redirects (no Location header).
            if file_size_mb < _RESUMABLE_MIN_FILE_MB * 2 and (
                "location" in err or "redirect" in err
            ):
                print(
                    f"↪ Upload failed ({e!s}); retrying with single-request upload…"
                )
                try:
                    response = upload_simple()
                except Exception as e2:
                    print(f"❌ Retry failed: {e2}")
                    return None
            else:
                print(f"❌ Error during video upload: {e}")
                return None

        if not response or "id" not in response:
            print("❌ Upload finished but no video id in response.")
            return None

        video_url = f"https://youtu.be/{response['id']}"
        print(f"📤 Video uploaded successfully! {video_url}")
        return video_url

    except Exception as e:
        print(f"❌ Error during video upload: {e}")
        return None


if __name__ == "__main__":
    video_file = "assets/video/lofi_video.mp4"
    uploaded = upload_video(file=video_file)
    if uploaded:
        print(f"Video uploaded: {uploaded}")

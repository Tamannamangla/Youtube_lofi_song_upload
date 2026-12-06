# Lofi YouTube Studio

Automated lofi music video generator and YouTube uploader with a modern web dashboard.

## Pipeline

1. **Audio**: Download via `yt-dlp` or upload MP3/WAV/M4A/FLAC/OGG/WebM (converted via `ffmpeg`)
2. **Lofi FX**: Slowed + reverb processing (`debug_lofi.py`)
3. **Metadata**: Title, description, and tags via Cohere (`caption_create.py`)
4. **Cover Art**: Generated via Gemini or Freepik (`image_gen.py`)
5. **Video**: Rendered to MP4 with MoviePy (`video_create.py`)
6. **Upload**: Uploaded to YouTube via YouTube Data API v3 (`youtube_upload.py`)

## Run Locally

Requires Python 3.10+ and `ffmpeg` installed (`brew install ffmpeg` on macOS).

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # add COHERE_API_KEY, GEMINI_API_KEY / FREEPIK_API_KEY
python web_app.py
```

Open `http://127.0.0.1:5050` in your browser.

## Deploying to Cloud (Render / Railway / Fly.io)

Because this pipeline uses **`ffmpeg`**, **MoviePy**, and long-running background video rendering, deploy it as a **Docker container service** (not serverless like Vercel):

- **Render** (easiest):
  1. Go to [dashboard.render.com](https://dashboard.render.com) → **New +** → **Web Service** → connect `Tamannamangla/Youtube_lofi_song_upload`.
  2. Render detects `render.yaml` / `Dockerfile` automatically (includes `ffmpeg`).
  3. Add your `.env` keys (`COHERE_API_KEY`, `GEMINI_API_KEY`, `FREEPIK_API_KEY`) under **Environment**.
- **Railway**:
  1. New Project → **Deploy from GitHub repo** → Railway builds `Dockerfile` automatically and injects `$PORT`.
- **Important Note on YouTube Upload OAuth**:
  - `youtube_upload.py` uses `InstalledAppFlow.run_local_server()` (a Desktop OAuth flow that opens `http://localhost` on the machine running the server).
  - In **Dry Run** mode, cloud deployments generate audio, captions, cover art, and downloadable MP4s out of the box.
  - To upload directly to YouTube from a cloud server, either switch `youtube_upload.py` to a **Web application** OAuth callback flow or generate your refresh token locally once and mount/upload `assets/oauth/token_*.json`.

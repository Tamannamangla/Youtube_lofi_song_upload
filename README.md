# YouTube Lofi Bot

## Web UI (easiest)

1. **Install** [FFmpeg](https://ffmpeg.org/) and ensure it’s on your `PATH`.
2. **Python deps:** `source new_venv/bin/activate` then `pip install -r requirements.txt`
3. **Secrets:** copy `.env.example` → `.env` and set at least:
   - `COHERE_API_KEY` — captions
   - `GEMINI_API_KEY` and/or `FREEPIK_API_KEY` — cover art (Gemini is tried first)
4. **YouTube:** place Google Cloud **Desktop** OAuth JSON as `client_secrets.json` in this folder (or upload/select another JSON in the UI).
5. **Run:** `python web_app.py` → open **http://127.0.0.1:5050**

The UI can **paste a YouTube URL** or **upload an audio file**, enter the **song name**, optionally **another `client_secrets.json`** (different GCP OAuth client) for a **different channel**, then run the full pipeline.  
On first upload with a given OAuth file, a browser window opens for Google sign-in; tokens are stored under `assets/oauth/`.

**Dry run:** check **Dry run** in the UI to run everything except YouTube (no OAuth file needed). Outputs go to `assets/audio/lofi.mp3`, `assets/captions/video_caption.json`, `assets/image/song_image.jpg`, and `assets/video/lofi_video.mp4`.

**Uploads:** Files **under 128 MB** use a **single-request** upload (avoids a common httplib2 + resumable “missing Location” error). Larger files use **resumable** chunks. Tune with `YOUTUBE_UPLOAD_HTTP_TIMEOUT` (seconds, default 7200), `YOUTUBE_UPLOAD_CHUNK_BYTES`, and `YOUTUBE_RESUMABLE_MIN_MB` (default `128` — above this size, resumable mode is used first).

## CLI

`python main.py` — uses `debug_lofi.process_file_to_lofi` for audio (same chain as the web app).

## Project layout

| Piece | Role |
|--------|------|
| `debug_lofi.py` | Full lofi effect chain |
| `download_song.py` | `yt-dlp` → `original.mp3` |
| `caption_create.py` | Cohere → `video_caption.json` |
| `image_gen.py` | Gemini (if key set) else Freepik |
| `video_create.py` | Still image + `lofi.mp3` → MP4 |
| `youtube_upload.py` | OAuth + upload |

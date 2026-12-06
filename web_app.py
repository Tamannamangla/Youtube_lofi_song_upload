"""
Local & cloud-ready web UI for the lofi YouTube pipeline.
Run from project root:  python web_app.py
Then open http://127.0.0.1:5050
"""
import argparse
import json
import os
import sys
import threading
import uuid
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)
load_dotenv(BASE_DIR / ".env")

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024  # 500 MB uploads

ALLOWED_AUDIO = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".webm"}

jobs: dict[str, dict] = {}


def _log(job_id: str, message: str) -> None:
    jobs[job_id]["logs"].append(str(message))
    print(f"[job {job_id[:8]}] {message}")


def resolve_client_secrets_path(
    uploaded_path: str | None,
    text_path: str | None,
) -> str:
    """Default client_secrets.json in project root, or uploaded file, or custom path."""
    if uploaded_path and os.path.isfile(uploaded_path):
        return str(Path(uploaded_path).resolve())
    raw = (text_path or "").strip() or "client_secrets.json"
    p = Path(raw)
    if not p.is_absolute():
        p = BASE_DIR / p
    return str(p.resolve())


def run_pipeline(
    job_id: str,
    song_name: str,
    source_type: str,
    youtube_url: str,
    upload_path: str | None,
    client_secrets_path: str,
    privacy_status: str,
    dry_run: bool = False,
) -> None:
    try:
        jobs[job_id]["status"] = "running"

        os.makedirs(BASE_DIR / "assets" / "audio", exist_ok=True)
        os.makedirs(BASE_DIR / "uploads", exist_ok=True)
        original_mp3 = str(BASE_DIR / "assets" / "audio" / "original.mp3")

        # --- Audio source ---
        jobs[job_id]["step"] = "audio"
        if source_type == "youtube":
            from download_song import download_audio

            _log(job_id, "Downloading audio from YouTube…")
            download_audio(youtube_url, output_path="assets/audio/original")
        else:
            if not upload_path or not os.path.isfile(upload_path):
                raise RuntimeError("Uploaded audio file is missing.")
            from pydub import AudioSegment
            from pydub.utils import which

            if not which("ffmpeg"):
                raise RuntimeError("ffmpeg not found in PATH (required for audio conversion).")
            _log(job_id, "Converting upload to MP3…")
            audio = AudioSegment.from_file(upload_path)
            audio.export(original_mp3, format="mp3")

        if not os.path.isfile(original_mp3):
            raise RuntimeError(f"Expected {original_mp3} after audio step.")

        # --- Lofi (debug_lofi.py) ---
        jobs[job_id]["step"] = "lofi"
        from debug_lofi import process_file_to_lofi

        _log(job_id, "Applying lofi processing (slowed + reverb)…")
        process_file_to_lofi(original_mp3, str(BASE_DIR / "assets" / "audio" / "lofi.mp3"))

        # --- Caption ---
        jobs[job_id]["step"] = "caption"
        from caption_create import generate_caption

        _log(job_id, "Generating YouTube metadata (Cohere)…")
        if not generate_caption(song_name):
            raise RuntimeError(
                "Caption generation failed (Cohere). Check COHERE_API_KEY, model access, and logs."
            )

        cap_path = BASE_DIR / "assets" / "captions" / "video_caption.json"
        if not cap_path.is_file():
            raise RuntimeError("Caption step did not produce video_caption.json")

        try:
            jobs[job_id]["caption_data"] = json.loads(cap_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass

        # --- Image ---
        jobs[job_id]["step"] = "image"
        from image_gen import generate_image_with_song_name

        _log(job_id, "Generating cover image (Gemini or Freepik)…")
        out_img = BASE_DIR / "assets" / "image" / "song_image.jpg"
        ok = generate_image_with_song_name(song_name, str(out_img))
        if not ok or not out_img.is_file():
            raise RuntimeError(
                "Image generation failed. Set GEMINI_API_KEY and/or FREEPIK_API_KEY."
            )
        jobs[job_id]["cover_url"] = f"/api/preview/image?t={job_id[:8]}"

        # --- Video ---
        jobs[job_id]["step"] = "video"
        from video_create import create_video

        _log(job_id, "Rendering video (MoviePy)…")
        (BASE_DIR / "assets" / "video").mkdir(parents=True, exist_ok=True)
        video_path = BASE_DIR / "assets" / "video" / "lofi_video.mp4"
        create_video(
            audio_path=str(BASE_DIR / "assets" / "audio" / "lofi.mp3"),
            image_path=str(out_img),
            output_path=str(video_path),
        )
        if not video_path.is_file():
            raise RuntimeError("Video file was not created.")
        jobs[job_id]["video_preview_url"] = f"/api/preview/video?t={job_id[:8]}"

        if dry_run:
            jobs[job_id]["step"] = "skipped_youtube"
            jobs[job_id]["dry_run"] = True
            jobs[job_id]["video_url"] = None
            jobs[job_id]["local_video_path"] = str(video_path.resolve())
            _log(job_id, "Dry run: skipping YouTube upload. Video and assets are ready.")
            jobs[job_id]["status"] = "done"
            _log(job_id, f"Dry run complete: {video_path.resolve()}")
            return

        # --- YouTube ---
        jobs[job_id]["step"] = "youtube"
        from youtube_upload import upload_video

        _log(
            job_id,
            "Uploading to YouTube… If prompted, complete sign-in in the browser window.",
        )
        url = upload_video(
            file=str(video_path),
            client_secrets_path=client_secrets_path,
            privacy_status=privacy_status,
            caption_path=str(cap_path),
        )
        if not url:
            raise RuntimeError("YouTube upload returned no URL (check console errors).")

        jobs[job_id]["status"] = "done"
        jobs[job_id]["dry_run"] = False
        jobs[job_id]["local_video_path"] = None
        jobs[job_id]["video_url"] = url
        _log(job_id, f"Done: {url}")
    except Exception as e:
        jobs[job_id]["status"] = "error"
        jobs[job_id]["error"] = str(e)
        _log(job_id, f"Error: {e}")
    finally:
        if upload_path and os.path.isfile(upload_path):
            try:
                p = Path(upload_path).resolve()
                uploads_dir = (BASE_DIR / "uploads").resolve()
                if p.parent == uploads_dir and p.name.startswith("in_"):
                    p.unlink(missing_ok=True)
            except OSError:
                pass


@app.route("/")
def index():
    return render_template("lofi_dashboard.html")


@app.route("/api/health")
def api_health():
    return jsonify({"status": "ok"})


@app.route("/api/preview/image")
def api_preview_image():
    img_path = BASE_DIR / "assets" / "image" / "song_image.jpg"
    if not img_path.is_file():
        return jsonify({"error": "No cover image generated yet."}), 404
    return send_file(img_path, mimetype="image/jpeg")


@app.route("/api/preview/video")
def api_preview_video():
    video_path = BASE_DIR / "assets" / "video" / "lofi_video.mp4"
    if not video_path.is_file():
        return jsonify({"error": "No video rendered yet."}), 404
    return send_file(video_path, mimetype="video/mp4")


@app.route("/api/start", methods=["POST"])
def api_start():
    song_name = (request.form.get("song_name") or "").strip()
    if not song_name:
        return jsonify({"error": "Song name is required."}), 400

    source_type = (request.form.get("source_type") or "youtube").strip()
    if source_type not in ("youtube", "upload"):
        return jsonify({"error": "Invalid source type."}), 400

    youtube_url = (request.form.get("youtube_url") or "").strip()
    privacy = (request.form.get("privacy") or "public").strip()
    if privacy not in ("public", "unlisted", "private"):
        privacy = "public"

    secrets_text = request.form.get("client_secrets_path", "").strip()
    secrets_file = request.files.get("client_secrets_file")
    uploaded_secrets_path = None
    if secrets_file and secrets_file.filename:
        fn = secure_filename(secrets_file.filename)
        if not fn.lower().endswith(".json"):
            return jsonify({"error": "OAuth client file must be a .json file."}), 400
        uid = uuid.uuid4().hex
        dest = BASE_DIR / "uploads" / f"oauth_client_{uid}_{fn}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        secrets_file.save(str(dest))
        uploaded_secrets_path = str(dest.resolve())

    dry_run = request.form.get("dry_run") in ("1", "on", "true", "yes")
    client_secrets_path = resolve_client_secrets_path(uploaded_secrets_path, secrets_text)

    if not dry_run and not os.path.isfile(client_secrets_path):
        return jsonify(
            {
                "error": f"OAuth client file not found: {client_secrets_path}. "
                "Use default client_secrets.json in the project folder or upload a Desktop OAuth JSON, "
                "or enable Dry run to skip YouTube."
            }
        ), 400

    upload_tmp = None
    if source_type == "youtube":
        if not youtube_url:
            return jsonify({"error": "Enter a YouTube URL or switch to file upload."}), 400
    else:
        audio_file = request.files.get("audio_file")
        if not audio_file or not audio_file.filename:
            return jsonify({"error": "Please choose an audio file to upload."}), 400
        ext = Path(audio_file.filename).suffix.lower()
        if ext not in ALLOWED_AUDIO:
            return jsonify(
                {"error": f"Unsupported format {ext}. Allowed: {', '.join(sorted(ALLOWED_AUDIO))}"}
            ), 400
        uid = uuid.uuid4().hex
        dest = BASE_DIR / "uploads" / f"in_{uid}{ext}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        audio_file.save(str(dest))
        upload_tmp = str(dest.resolve())

    job_id = uuid.uuid4().hex
    jobs[job_id] = {
        "status": "queued",
        "step": "",
        "logs": [],
        "error": None,
        "video_url": None,
        "dry_run": dry_run,
        "local_video_path": None,
        "cover_url": None,
        "video_preview_url": None,
        "caption_data": None,
    }

    thread = threading.Thread(
        target=run_pipeline,
        args=(
            job_id,
            song_name,
            source_type,
            youtube_url,
            upload_tmp,
            client_secrets_path,
            privacy,
            dry_run,
        ),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def api_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found."}), 404
    return jsonify(job)


def main() -> None:
    default_host = os.environ.get("HOST") or ("0.0.0.0" if "PORT" in os.environ else "127.0.0.1")
    default_port = int(os.environ.get("PORT", "5050"))

    parser = argparse.ArgumentParser(description="Run Lofi YouTube Studio web UI.")
    parser.add_argument("--host", default=default_host)
    parser.add_argument("--port", type=int, default=default_port)
    args = parser.parse_args()

    print(f"Open http://{args.host}:{args.port} in your browser.")
    app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()

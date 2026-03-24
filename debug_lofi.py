"""
Lofi audio processing (full pipeline effects from your debug script).
Import `process_file_to_lofi` for the web app and other modules.
"""
from pydub import AudioSegment, effects
from pydub.utils import which
from pydub.generators import WhiteNoise
import os


def _ensure_ffmpeg():
    ffmpeg_path = which("ffmpeg")
    if not ffmpeg_path:
        raise RuntimeError(
            "FFmpeg not found in PATH. Install ffmpeg and ensure it is available."
        )
    AudioSegment.converter = ffmpeg_path
    return ffmpeg_path


def apply_lofi_effects(audio: AudioSegment) -> AudioSegment:
    """Apply the full lofi chain to an AudioSegment."""
    print("1️⃣ Slowing down and pitching down...")
    slow_factor = 0.82
    slowed = audio._spawn(
        audio.raw_data,
        overrides={"frame_rate": int(audio.frame_rate * slow_factor)},
    ).set_frame_rate(audio.frame_rate)

    print("2️⃣ Applying vintage EQ (Low-pass and High-pass filters)...")
    filtered = slowed.low_pass_filter(3000).high_pass_filter(250)

    print("3️⃣ Adding multi-tap delay (Reverb)...")
    reverb = filtered
    delay_ms = 150
    decay_db = 6
    repeats = 3
    for i in range(1, repeats + 1):
        echo = filtered - (decay_db * i)
        echo = AudioSegment.silent(duration=delay_ms * i) + echo
        reverb = reverb.overlay(echo)

    print("4️⃣ Adding analog tape hiss...")
    noise = WhiteNoise().to_audio_segment(duration=len(reverb), volume=-35)
    tape_hiss = noise.low_pass_filter(4000).high_pass_filter(500)
    mixed = reverb.overlay(tape_hiss)

    print("5️⃣ Normalizing final audio...")
    return effects.normalize(mixed)


def process_file_to_lofi(
    input_path: str = "assets/audio/original.mp3",
    output_path: str = "assets/audio/lofi.mp3",
) -> str:
    """
    Load audio from input_path, apply lofi effects, export to output_path.
    Returns output_path on success.
    """
    _ensure_ffmpeg()
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file does not exist: {input_path}")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    audio = AudioSegment.from_file(input_path)
    print(f"✅ Loaded audio. Duration: {audio.duration_seconds:.2f} seconds")

    lofi_audio = apply_lofi_effects(audio)

    print("📤 Exporting with lo-fi effect...")
    lofi_audio.export(output_path, format="mp3")

    if not os.path.exists(output_path):
        raise RuntimeError(f"Export failed: {output_path} not found")

    print(f"✅ File exported successfully: {output_path}")
    return output_path


if __name__ == "__main__":
    input_path = "assets/audio/original.mp3"
    output_path = "assets/audio/lofi.mp3"
    ffmpeg_path = _ensure_ffmpeg()
    print("🎬 ffmpeg path detected:", ffmpeg_path)
    try:
        process_file_to_lofi(input_path, output_path)
    except Exception as e:
        print("❌ ERROR during processing:", e)

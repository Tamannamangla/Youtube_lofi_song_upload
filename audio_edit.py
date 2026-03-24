
from pydub import AudioSegment
import os
from pydub.utils import which

AudioSegment.ffmpeg = which("ffmpeg")

def apply_lofi_effect(input_path='assets/audio/original.mp3', output_path='assets/audio/lofi.mp3'):
    try:
        if not os.path.exists(input_path):
            print(f"❌ The file {input_path} does not exist.")
            return
        
        audio = AudioSegment.from_file(input_path)
        print(f"🎧 Loaded audio file: {input_path} with duration: {audio.duration_seconds} seconds.")
        
        slowed = audio._spawn(audio.raw_data, overrides={
            "frame_rate": int(audio.frame_rate * 0.85)
        }).set_frame_rate(audio.frame_rate)

        slowed = slowed + 5

        # Try export without codec parameter
        slowed.export(output_path, format="mp3")
        print(f"🎧 Audio processed and saved to {output_path}.")

        if os.path.exists(output_path):
            print("✅ File created successfully.")
        else:
            print("❌ File not found after export.")
        
    except Exception as e:
        print(f"❌ An error occurred: {e}")


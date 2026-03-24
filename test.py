from pydub import AudioSegment

input_path = 'assets/audio/original.mp3'
try:
    audio = AudioSegment.from_file(input_path)
    print("Audio file loaded successfully.")
except Exception as e:
    print(f"Error loading audio file: {e}")
audio = AudioSegment.from_file(input_path)
print(f"Audio Duration: {audio.duration_seconds} seconds")

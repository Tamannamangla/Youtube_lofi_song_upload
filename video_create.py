# video_create.py
from moviepy.audio.io.AudioFileClip import AudioFileClip
from moviepy.video.VideoClip import ImageClip
from PIL import Image
import numpy as np


def create_video(audio_path='assets/audio/lofi.mp3',
                 image_path='assets/image/song_image.jpg',
                 output_path='assets/video/lofi_video.mp4'):
    audio = AudioFileClip(audio_path)

    # Open image with Pillow for resizing
    pil_image = Image.open(image_path)
    pil_image = pil_image.resize((1280, 720), Image.Resampling.LANCZOS)

    # Convert Pillow image to NumPy array
    img_array = np.array(pil_image)

    # Create ImageClip from NumPy array (MoviePy 2: with_duration, with_audio)
    image = ImageClip(img_array).with_duration(audio.duration)
    video = image.with_audio(audio)

    video.write_videofile(output_path, fps=24, logger=None)
    print("🎬 Video created.")

from download_song import download_audio
from debug_lofi import process_file_to_lofi
from image_gen import generate_image_with_song_name
from video_create import create_video
from youtube_upload import upload_video
import json
from caption_create import generate_caption  # Import the caption generation function

YOUTUBE_URL = "https://youtu.be/Es4NrOnoNb4?si=QqITScpkxU_cPM7V"

def load_caption_data():
    try:
        # Load the generated title, description, hashtags, and tags from the JSON file
        with open("assets/captions/video_caption.json", 'r') as file:
            caption_data = json.load(file)
        return caption_data
    except Exception as e:
        print(f"❌ Error loading caption data: {e}")
        return None

if __name__ == "__main__":
    # Step 1: Download the audio from YouTube
    print("Downloading audio...")
    download_audio(YOUTUBE_URL)  # Download the YouTube video audio
    
    # # Step 2: Apply the lofi effect to the audio
    print("Applying lofi effect...")
    process_file_to_lofi()  # Lofi chain from debug_lofi.py

    # Step 3: Input the song name dynamically (or set a fixed name)
    song_name = input("Enter the song name: ")  # Prompt for dynamic song name input

    # Step 4: Generate title, description, and tags using Cohere
    print("Generating captions...")
    # generate_caption(song_name)  # This will generate the content and save it to video_caption.json

    # Step 5: Load the generated caption data from the JSON file
    caption_data = load_caption_data()

    if caption_data:
        print("Generating video image...")
        # Use the song name directly for image generation
        song_name_for_image = song_name
        generate_image_with_song_name(song_name_for_image)  # Generate the image with the song title
    else:
        print("❌ Failed to load caption data")

    # Step 6: Create the video using the generated image and audio
    print("Creating video...")
    create_video()  # Create the video using the generated image and audio

    # Step 7: Upload the video to YouTube (optional)
    upload_video()  # Uncomment this to upload the video to YouTube

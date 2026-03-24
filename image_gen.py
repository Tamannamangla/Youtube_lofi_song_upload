"""
Cover image generation: prefers Gemini when GEMINI_API_KEY is set, else Freepik (FREEPIK_API_KEY).
"""
import os
import time
import requests
from io import BytesIO
from PIL import Image

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyDU47CzIRFXYX8HmqZZ4RpRUJcK-BnzV9U").strip()
FREEPIK_API_KEY = os.environ.get("FREEPIK_API_KEY", "FPSXf566fc264ef3c39fa215f606642aa651").strip()


def _build_prompt(song_name: str) -> str:
    return f"""Generate an aesthetic and emotionally rich image of a woman in a calm, introspective setting. The atmosphere should be soft and cinematic, with warm tones, light grain, and gentle lighting, reminiscent of a lofi music cover. The woman may be listening to music with headphones or lost in her thoughts.

Include the song title explicitly and clearly as part of the visual scene: "{song_name}"

The text should be clearly visible yet naturally blended into the scene. Use an elegant, handwritten or calligraphic font style that complements the lofi aesthetic. Position the text subtly, either in the lower third, top left, or center — wherever it feels artistically balanced. The text color should contrast gently with the background (e.g., soft white, beige, or muted pastel tones).

Ensure the overall composition feels peaceful, nostalgic, and emotionally immersive."""


def _generate_image_gemini(song_name: str, output_path: str) -> bool:
    from google import genai
    from google.genai import types

    prompt = _build_prompt(song_name)
    client = genai.Client(api_key=GEMINI_API_KEY)

    response = client.models.generate_content(
        model="gemini-2.0-flash-exp-image-generation",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["Text", "Image"],
        ),
    )

    if not response.candidates:
        print("❌ No response from Gemini.")
        return False

    for part in response.candidates[0].content.parts:
        if part.inline_data is not None and part.inline_data.data:
            os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
            img = Image.open(BytesIO(part.inline_data.data))
            if output_path.lower().endswith((".jpg", ".jpeg")):
                img = img.convert("RGB")
            img.save(output_path)
            print(f"✅ Image saved (Gemini) at {output_path}")
            return True

    print("❌ No image in Gemini response.")
    return False


def _generate_image_freepik(song_name: str, output_path: str) -> bool:
    prompt = _build_prompt(song_name)
    mystic_url = "https://api.freepik.com/v1/ai/mystic"
    headers = {
        "x-freepik-api-key": FREEPIK_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": prompt,
        "model": "fluid",
        "aspect_ratio": "widescreen_16_9",
    }

    print(f"🧠 Sending request to Freepik Mystic for '{song_name}'...")
    response = requests.post(mystic_url, headers=headers, json=payload, timeout=120)
    response.raise_for_status()

    response_data = response.json().get("data", {})
    task_id = response_data.get("task_id")
    if not task_id:
        print("❌ Could not retrieve task_id from Freepik.")
        return False

    print(f"✅ Task started! Task ID: {task_id}")
    status_url = f"{mystic_url}/{task_id}"

    for _ in range(30):
        time.sleep(5)
        poll = requests.get(
            status_url,
            headers={"x-freepik-api-key": FREEPIK_API_KEY},
            timeout=60,
        )
        if poll.status_code != 200:
            print(f"⚠️ Error checking status: {poll.text}")
            continue
        poll_data = poll.json().get("data", {})
        status = poll_data.get("status")
        if status == "COMPLETED":
            images = poll_data.get("generated", [])
            if not images:
                print("❌ Task completed but no image URL was returned.")
                return False
            image_url = images[0]
            img_data = requests.get(image_url, timeout=120).content
            img = Image.open(BytesIO(img_data))
            os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
            if output_path.lower().endswith((".jpg", ".jpeg")):
                img = img.convert("RGB")
            img.save(output_path)
            print(f"🎉 Image saved (Freepik) at {output_path}")
            return True
        if status == "FAILED":
            print("❌ Freepik failed to generate the image.")
            return False
        print(f"   Status: {status}...")

    print("❌ Timed out waiting for Freepik.")
    return False


def generate_image_with_song_name(song_name, output_path="assets/image/song_image.jpg"):
    """
    Generate cover art. Uses Gemini if GEMINI_API_KEY is set, otherwise Freepik if FREEPIK_API_KEY is set.
    Returns True if an image file was written successfully.
    """
    if GEMINI_API_KEY:
        try:
            if _generate_image_gemini(song_name, output_path):
                return True
        except Exception as e:
            print(f"❌ Gemini image error: {e}")
            if FREEPIK_API_KEY:
                print("↪ Falling back to Freepik...")
            else:
                return False

    if not FREEPIK_API_KEY:
        print(
            "❌ Set GEMINI_API_KEY and/or FREEPIK_API_KEY in your environment "
            "(see README / .env.example)."
        )
        return False

    try:
        return bool(_generate_image_freepik(song_name, output_path))
    except Exception as e:
        print(f"❌ Error communicating with Freepik API: {e}")
        return False


if __name__ == "__main__":
    generate_image_with_song_name("Paro (Lofi)")

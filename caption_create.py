import cohere
import json
import os
import re

_cohere_client = None


def _get_cohere():
    global _cohere_client
    if _cohere_client is None:
        key = os.environ.get("COHERE_API_KEY", "").strip()
        if not key:
            raise RuntimeError(
                "COHERE_API_KEY is not set. Export it in your shell or add it to a .env file."
            )
        _cohere_client = cohere.ClientV2(key)
    return _cohere_client

DISCLAIMER = """
DISCLAIMER: This Following Audio/Video is Strictly meant for Promotional Purposes. We Do not Wish to make any Commercial Use of this & Intended to Showcase the Creativity Of the Artist Involved.
The original Copyright(s) is (are) Solely owned by the Companies/Original-Artist(s)/Record-label(s). All the contents are intended to Showcase the creativity of the artist involved and are strictly done for promotional purposes.
*DISCLAIMER: As per the 3rd Section of Fair use guidelines Borrowing small bits of material from an original work is more likely to be considered fair use. Copyright Disclaimer Under Section 107 of the Copyright Act 1976, allowance is made for fair use.
"""

def generate_caption(song_name) -> bool:
    """
    Generate and write assets/captions/video_caption.json.
    Returns True on success, False if the API failed or JSON was invalid (file may be unchanged).
    """
    print(f"🧠 Generating YouTube metadata for: {song_name}...")
    raw_content = ""

    prompt = f"""
    You are an expert YouTube SEO manager for a Lo-Fi music channel.
    Generate metadata for a lo-fi remix of the song '{song_name}'.
    
    You MUST respond ONLY with a valid JSON object matching this exact schema:
    {{
        "title": "A catchy, trendy YouTube title (include 'lofi' or 'slowed')",
        "description": "2-3 sentences of relaxing, nostalgic description setting a chill vibe.",
        "tags": ["lofi", "chill beats", "aesthetic", "tag4", "tag5"]
    }}
    Do not include markdown formatting, backticks, or conversational text. Return ONLY the JSON object.
    """

    try:
        co = _get_cohere()
        response = co.chat(
            # 👇 THIS IS THE FIX: Swapped back to the model you know works 👇
            model="command-a-03-2025", 
            messages=[{"role": "user", "content": prompt}]
        )
        
        raw_content = response.message.content[0].text.strip()
        
        # Cleanup: Strip markdown code blocks just in case the AI adds them
        json_string = re.sub(r"^```json\n|```$", "", raw_content, flags=re.MULTILINE).strip()
        
        # Parse: Load the JSON string into a Python dictionary
        ai_data = json.loads(json_string)

        # Assemble: Build the final description with hashtags and disclaimer
        hashtags = " ".join([f"#{tag.replace(' ', '')}" for tag in ai_data.get("tags", [])])
        
        final_description = (
            f"{ai_data.get('title')}\n\n"
            f"{ai_data.get('description')}\n\n"
            f"{hashtags}\n\n"
            f"{DISCLAIMER.strip()}"
        )

        # Build final dictionary
        video_caption = {
            "title": ai_data.get("title"),
            "description": final_description,
            "tags": ai_data.get("tags", [])
        }

        # File Handling: Ensure the directory exists before saving
        output_dir = "assets/captions"
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, "video_caption.json")

        with open(output_path, 'w', encoding='utf-8') as file:
            json.dump(video_caption, file, indent=4, ensure_ascii=False)

        print(f"✅ Captions successfully generated and saved to {output_path}")
        return True

    except json.JSONDecodeError:
        print("❌ Error: The AI did not return a valid JSON format.")
        print("Raw AI Output for debugging:\n", raw_content)
        return False
    except Exception as e:
        print(f"❌ Error generating caption: {e}")
        return False


if __name__ == "__main__":
    import sys

    name = sys.argv[1] if len(sys.argv) > 1 else "Test Song"
    ok = generate_caption(name)
    sys.exit(0 if ok else 1)
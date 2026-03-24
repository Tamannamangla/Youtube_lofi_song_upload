# download_song.py

import yt_dlp

def download_audio(youtube_url, output_path='assets/audio/original'):
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': output_path,
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'prefer_ffmpeg': True,
        'overwrites': True  # 👈 ensures overwriting of 'original.mp3'
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([youtube_url])
    
    print("✅ Audio downloaded and converted to MP3.")


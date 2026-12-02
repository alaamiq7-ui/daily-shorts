"""Generate an English cartoon Short using Cloudflare Workers AI images + Edge TTS + FFmpeg.

This is an automated illustrated-motion workflow, not full AI character acting/video generation.
"""
import base64
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import requests

ACCOUNT = os.environ["CLOUDFLARE_ACCOUNT_ID"].strip()
TOKEN = os.environ["CLOUDFLARE_API_TOKEN"].strip()
OPENROUTER = os.environ["OPENROUTER_API_KEY"].strip()
OUT = Path("output/cartoon")
OUT.mkdir(parents=True, exist_ok=True)
API = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/@cf/black-forest-labs/flux-1-schnell"
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

def run(cmd):
    subprocess.run(cmd, check=True)

def make_story():
    prompt = """Create an original, child-friendly 40-50 second animated story for ages 6-10.
Use a mix of original 3D cartoon character types: anthropomorphic fruit/vegetable people
and/or original human cartoon children. Rotate the type of cast each story.
Use a polished colorful 3D animated-movie look, expressive faces, cinematic lighting.
English only, simple vocabulary, warm ending, no scary or harmful events, no copyrighted
characters or franchises. Return JSON only with keys title, description, narration,
characters (array of short visual descriptions), scenes (array of exactly 4 objects,
each with visual_prompt and narration_part). Each scene prompt must repeat the relevant
character appearance details so characters stay as consistent as possible."""
    r = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {OPENROUTER}", "Content-Type": "application/json"},
        json={"model": "openrouter/free", "messages": [{"role": "user", "content": prompt}]},
        timeout=120,
    )
    r.raise_for_status()
    raw = r.json()["choices"][0]["message"]["content"]
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        raise RuntimeError("Story model did not return JSON")
    data = json.loads(match.group(0))
    if not data.get("title") or not data.get("narration") or len(data.get("scenes", [])) != 4:
        raise RuntimeError("Story JSON is missing required fields or does not contain exactly four scenes")
    return data

def make_image(prompt, target):
    payload = {"prompt": prompt + ". Vertical 9:16 composition, full scene, no text, no watermark."}
    last = None
    for attempt in range(3):
        try:
            response = requests.post(API, headers=HEADERS, json=payload, timeout=180)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "image/" in content_type:
                target.write_bytes(response.content)
                return
            body = response.json()
            if not body.get("success", True):
                raise RuntimeError(str(body.get("errors", "Cloudflare image request failed"))[:500])
            image_data = body.get("result", {}).get("image")
            if not image_data:
                raise RuntimeError("Cloudflare response did not contain result.image")
            target.write_bytes(base64.b64decode(image_data))
            return
        except Exception as exc:
            last = exc
            if attempt < 2:
                time.sleep(8 * (attempt + 1))
    raise RuntimeError(f"Image generation failed after retries: {last}")

def main():
    if not ACCOUNT or not TOKEN or not OPENROUTER:
        raise RuntimeError("Missing required Cloudflare or OpenRouter GitHub Secrets")
    story = make_story()
    (OUT / "storyboard.json").write_text(json.dumps(story, indent=2), encoding="utf-8")
    clips = []
    for index, scene in enumerate(story["scenes"], 1):
        image_path = OUT / f"scene_{index}.png"
        clip_path = OUT / f"scene_{index}.mp4"
        print(f"Generating cartoon scene {index}/4")
        make_image(scene["visual_prompt"], image_path)
        # Subtle pan/zoom gives still artwork motion; it is not character animation.
        run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(image_path),
            "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,zoompan=z='min(zoom+0.0008,1.08)':d=300:s=720x1280:fps=30,setsar=1",
            "-t", "10", "-r", "30", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            str(clip_path)
        ])
        clips.append(clip_path)
    concat_file = OUT / "clips.txt"
    concat_file.write_text("".join(f"file '{p.resolve()}'\n" for p in clips), encoding="utf-8")
    silent = OUT / "silent.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(silent)])
    narration = OUT / "narration.mp3"
    run([sys.executable, "-m", "edge_tts", "--voice", "en-US-AnaNeural", "--text", story["narration"], "--write-media", str(narration)])
    final = OUT / "short.mp4"
    run(["ffmpeg", "-y", "-i", str(silent), "-i", str(narration), "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(final)])
    probe = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-of", "json", str(final)], text=True)
    streams = json.loads(probe).get("streams", [])
    if not any(s.get("codec_type") == "video" and s.get("width") == 720 and s.get("height") == 1280 for s in streams):
        raise RuntimeError("Output MP4 failed vertical video validation")
    if not any(s.get("codec_type") == "audio" for s in streams):
        raise RuntimeError("Output MP4 has no audio stream")
    metadata = {"title": story["title"], "description": story.get("description", ""),
                "language": "English", "render_mode": "AI-generated still images with FFmpeg camera motion",
                "note": "This is illustrated motion graphics, not full AI character animation."}
    (OUT / "meta.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"SUCCESS: {final} ({final.stat().st_size} bytes)")

if __name__ == "__main__":
    main()

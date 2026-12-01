"""Pick a fresh idea with OpenRouter, ask a local MoneyPrinterTurbo server to
render a 9:16 video, download it, and save title/description next to it."""
import json, os, re, sys, time
import requests
from urllib.parse import urljoin

OR_KEY = os.environ["OPENROUTER_API_KEY"]
MPT = os.environ.get("MPT_URL", "http://127.0.0.1:8080")
LANG = os.environ.get("VIDEO_LANGUAGE", "en-US")
# English Edge TTS voice supported by MoneyPrinterTurbo.
VOICE = os.environ.get("VOICE_NAME", "en-US-AnaNeural")
GENRES = [
    "kindness and helping others",
    "friendship",
    "curiosity and discovery",
    "animal adventures",
    "sharing and teamwork",
    "colors, shapes and numbers",
    "gentle problem-solving",
    "caring for nature",
]
OUT = os.environ.get("OUT_DIR", "output")
os.makedirs(OUT, exist_ok=True)


def get_idea():
    import random
    genre = random.choice(GENRES)
    prompt = (
        "Create ONE original, cheerful 45-60 second vertical animated cartoon story for young children (ages 4-8). "
        f"Theme: {genre}. "
        "The entire video must be in simple, natural ENGLISH. "
        "Use a small cast of cute, friendly original cartoon characters (animals or imaginative creatures), "
        "bright colorful 2D/3D cartoon animation, playful backgrounds, and a warm positive ending. "
        "Keep the story gentle, safe, funny or heartwarming, easy for children to understand, "
        "with one simple positive lesson such as kindness, sharing, curiosity or teamwork. "
        "Do not include violence, danger, frightening scenes, bullying, adult topics, politics, religion, "
        "or copyrighted characters/franchises. "
        "Reply with valid JSON only, with exactly these fields: "
        '{"subject":"...","title":"...","description":"...","script":"...","terms":["..."]}. '
        "Write subject, title, description and script in ENGLISH. "
        "The script is a natural voice-over of about 90-115 simple words, with short sentences and dialogue if useful. "
        "Title: catchy and child-friendly, under 60 characters. "
        "Description: 1-2 short English sentences plus 3-4 relevant hashtags. "
        "Terms: 6-8 short ENGLISH stock-video search phrases specifically requesting cute 2D/3D cartoon animation, "
        "animated animals, colorful cartoon backgrounds, and visuals matching the story; do not use generic live-action terms. "
        "Do not add markdown fences or any text outside the JSON."
    )
    for _ in range(3):
        try:
            r = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {OR_KEY}"},
                json={"model": "openrouter/free",
                      "messages": [{"role": "user", "content": prompt}]},
                timeout=120,
            )
            text = r.json()["choices"][0]["message"]["content"]
            m = re.search(r"\{.*\}", text, re.S)
            idea = json.loads(m.group(0))
            if idea.get("subject") and idea.get("title") and idea.get("script"):
                idea.setdefault("description", idea["title"])
                return idea
        except Exception as e:  # free models are flaky, retry
            print("idea attempt failed:", e, file=sys.stderr)
            time.sleep(10)
    raise SystemExit("could not get an idea from OpenRouter")


def make_video(idea):
    body = {
        "video_subject": idea["subject"],
        "video_script": idea["script"],
        "video_terms": idea.get("terms") or None,
        "video_source": os.environ.get("VIDEO_SOURCE", "pixabay"),
        "video_language": LANG,
        "voice_name": VOICE,
        "video_aspect": "9:16",
        "video_count": 1,
        "match_materials_to_script": True,
    }
    r = requests.post(f"{MPT}/api/v1/videos", json=body, timeout=60)
    r.raise_for_status()
    task_id = r.json()["data"]["task_id"]
    print("task:", task_id)
    for _ in range(160):  # ~40 min max
        time.sleep(15)
        d = requests.get(f"{MPT}/api/v1/tasks/{task_id}", timeout=60).json()["data"]
        print("state", d.get("state"), "progress", d.get("progress"))
        if d.get("state") == -1:
            raise SystemExit("video generation failed")
        if d.get("state") == 1 and d.get("videos"):
            return d["videos"][0]
    raise SystemExit("timed out waiting for video")


if __name__ == "__main__":
    idea = get_idea()
    print("idea:", idea)
    url = make_video(idea)
    # MoneyPrinterTurbo normally returns a relative /tasks/... URL when no
    # public endpoint is configured. Resolve it against the local API base.
    video_url = urljoin(MPT.rstrip("/") + "/", url)
    data = requests.get(video_url, timeout=300)
    data.raise_for_status()
    if not data.content:
        raise SystemExit("MoneyPrinterTurbo returned an empty video file")
    with open(f"{OUT}/short.mp4", "wb") as f:
        f.write(data.content)
    with open(f"{OUT}/meta.json", "w", encoding="utf-8") as f:
        json.dump(idea, f, ensure_ascii=False, indent=2)
    print("saved", f"{OUT}/short.mp4")

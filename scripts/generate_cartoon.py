"""Create a short English cartoon story: AI scene art + scene-matched dialogue + muxed MP4.
Cloudflare FLUX creates still artwork; FFmpeg adds camera motion. This is not full character animation.
"""
import base64,json,os,re,subprocess,sys,time
from pathlib import Path
import requests
ACCOUNT=os.environ["CLOUDFLARE_ACCOUNT_ID"].strip()
TOKEN=os.environ["CLOUDFLARE_API_TOKEN"].strip()
OPENROUTER=os.environ["OPENROUTER_API_KEY"].strip()
ROOT=Path("output/cartoon"); WORK=ROOT/"working"; DELIVERY=ROOT/"delivery"
WORK.mkdir(parents=True,exist_ok=True); DELIVERY.mkdir(parents=True,exist_ok=True)
API=f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/@cf/black-forest-labs/flux-1-schnell"
HEADERS={"Authorization":f"Bearer {TOKEN}","Content-Type":"application/json"}
def run(cmd): subprocess.run(cmd,check=True)
def make_story():
 prompt="""Write an ORIGINAL fast-paced 45-60 second English-language vertical cartoon short.
MANDATORY PREMISE: In a strange village, every person has a visible magical counter that
increases every time they say the exact word HELLO. At 100 HELLOs, they unlock a unique
superpower. Build the entire episode around this rule. Include a dramatic problem, rivalry
or betrayal/misunderstanding, escalating action, a surprising twist, and an exciting payoff
or cliffhanger. NO moral lesson, sermon, life advice, or "importance of..." ending.
Use original characters: choose anthropomorphic fruit/vegetable people OR human cartoon
villagers for this episode; future episodes can alternate. Style: polished cinematic 3D
animated feature, expressive faces, dramatic lighting, colourful detailed village, dynamic
action staging. Return JSON only: title, description, characters (objects name and
visual_description), scenes (exactly 6 objects: visual_prompt, speaker, dialogue).
Each scene advances the plot. Dialogue is natural spoken English, 6-14 words per scene.
Scene 1 establishes rule and hero; 2-3 build conflict; 4 has action; 5 reveals twist;
6 delivers surprise/payoff or cliffhanger. Repeat character descriptions in relevant
visual prompts for consistency. No words, letters, numbers, subtitles or watermarks in
images; counters may be glowing symbols without legible digits. Child-friendly fantasy peril."""
 r=requests.post("https://openrouter.ai/api/v1/chat/completions",headers={"Authorization":f"Bearer {OPENROUTER}","Content-Type":"application/json"},json={"model":"openrouter/free","messages":[{"role":"user","content":prompt}]},timeout=150)
 r.raise_for_status(); raw=r.json()["choices"][0]["message"]["content"]; m=re.search(r"\{.*\}",raw,re.S)
 if not m: raise RuntimeError("Story model did not return JSON")
 d=json.loads(m.group(0))
 if not d.get("title") or len(d.get("scenes",[]))!=6: raise RuntimeError("Story must contain exactly six scenes")
 for i,s in enumerate(d["scenes"],1):
  if not all(s.get(k) for k in ("visual_prompt","speaker","dialogue")): raise RuntimeError(f"Scene {i} is incomplete")
 return d
def make_image(prompt,target):
 payload={"prompt":prompt+". Portrait vertical 9:16 cinematic 3D animated movie frame, detailed full scene, no text, no captions, no watermark."}
 last=None
 for n in range(3):
  try:
   r=requests.post(API,headers=HEADERS,json=payload,timeout=180); r.raise_for_status()
   if "image/" in r.headers.get("content-type",""): target.write_bytes(r.content); return
   body=r.json()
   if not body.get("success",True): raise RuntimeError(str(body.get("errors","Cloudflare image request failed"))[:400])
   encoded=body.get("result",{}).get("image")
   if not encoded: raise RuntimeError("Cloudflare response has no image data")
   target.write_bytes(base64.b64decode(encoded)); return
  except Exception as e:
   last=e
   if n<2: time.sleep(8*(n+1))
 raise RuntimeError(f"Scene image generation failed: {last}")
def duration(path):
 v=subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],text=True).strip()
 return max(3.0,float(v)+0.8)
def main():
 if not ACCOUNT or not TOKEN or not OPENROUTER: raise RuntimeError("Missing Cloudflare or OpenRouter GitHub Secrets")
 story=make_story(); (DELIVERY/"storyboard.json").write_text(json.dumps(story,indent=2),encoding="utf-8")
 clips=[]; voices=["en-US-GuyNeural","en-US-JennyNeural","en-US-ChristopherNeural","en-US-AriaNeural"]
 for i,s in enumerate(story["scenes"],1):
  print(f"Building story scene {i}/6: {s['speaker']}")
  img=WORK/f"scene_{i}.png"; aud=WORK/f"scene_{i}.mp3"; silent=WORK/f"scene_{i}_silent.mp4"; clip=WORK/f"scene_{i}_with_audio.mp4"
  make_image(s["visual_prompt"],img)
  run([sys.executable,"-m","edge_tts","--voice",voices[(i-1)%len(voices)],"--text",s["dialogue"],"--write-media",str(aud)])
  frames=int(duration(aud)*30)
  run(["ffmpeg","-y","-loop","1","-i",str(img),"-vf",f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,zoompan=z='min(zoom+0.0007,1.06)':d={frames}:s=720x1280:fps=30,setsar=1","-frames:v",str(frames),"-an","-c:v","libx264","-pix_fmt","yuv420p",str(silent)])
  # Dialogue is muxed into its corresponding scene before clips are joined.
  run(["ffmpeg","-y","-i",str(silent),"-i",str(aud),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","128k","-shortest","-movflags","+faststart",str(clip)])
  clips.append(clip)
 concat=WORK/"concat.txt"; concat.write_text("".join(f"file '{p.resolve()}'\n" for p in clips),encoding="utf-8")
 final=DELIVERY/"short.mp4"
 run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy","-movflags","+faststart",str(final)])
 streams=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries","stream=codec_type,width,height","-of","json",str(final)],text=True)).get("streams",[])
 if not any(x.get("codec_type")=="video" and x.get("width")==720 and x.get("height")==1280 for x in streams): raise RuntimeError("Final MP4 failed vertical video validation")
 if not any(x.get("codec_type")=="audio" for x in streams): raise RuntimeError("Final MP4 has no embedded audio")
 meta={"title":story["title"],"description":story.get("description",""),"language":"English","format":"MP4 720x1280","audio":"Dialogue embedded scene-by-scene in short.mp4","render_mode":"AI-generated 3D-style still scenes with FFmpeg camera motion"}
 (DELIVERY/"meta.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
 print(f"SUCCESS: {final} ({final.stat().st_size} bytes); audio embedded in MP4")
if __name__=="__main__": main()

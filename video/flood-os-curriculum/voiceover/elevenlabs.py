"""Generate the narration with ElevenLabs, one file per scene, into assets/vo/<scene>.mp3.

    export ELEVENLABS_API_KEY=...            # your key; never commit it
    python voiceover/elevenlabs.py                       # default narrator voice
    python voiceover/elevenlabs.py --voice <voice_id>    # e.g. your own cloned voice
    python voiceover/elevenlabs.py --only s05_filter     # redo one line

Standard library only. Each request passes the neighbouring lines as context
(previous_text / next_text) so the read sounds continuous across scenes.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DEFAULT_VOICE = "nPczCjzI2devNBz1zQrb"  # "Brian", a stock ElevenLabs narrator voice
API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default=os.environ.get("ELEVENLABS_VOICE_ID", DEFAULT_VOICE))
    ap.add_argument("--model", default="eleven_multilingual_v2")
    ap.add_argument("--only", nargs="*", help="scene ids to (re)generate")
    ap.add_argument("--stability", type=float, default=0.5)
    ap.add_argument("--similarity", type=float, default=0.75)
    ap.add_argument("--style", type=float, default=0.15)
    a = ap.parse_args()

    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("Set ELEVENLABS_API_KEY first.")

    scenes = json.load(open(os.path.join(ROOT, "script.json")))["scenes"]
    out = os.path.join(ROOT, "assets", "vo")
    os.makedirs(out, exist_ok=True)
    for i, s in enumerate(scenes):
        if a.only and s["id"] not in a.only:
            continue
        body = {
            "text": s["vo"],
            "model_id": a.model,
            "voice_settings": {"stability": a.stability, "similarity_boost": a.similarity,
                               "style": a.style, "use_speaker_boost": True},
        }
        if i > 0:
            body["previous_text"] = scenes[i - 1]["vo"]
        if i < len(scenes) - 1:
            body["next_text"] = scenes[i + 1]["vo"]
        req = urllib.request.Request(API.format(voice=a.voice), data=json.dumps(body).encode(),
                                     headers={"xi-api-key": key, "Content-Type": "application/json",
                                              "Accept": "audio/mpeg"})
        try:
            audio = urllib.request.urlopen(req, timeout=120).read()
        except urllib.error.HTTPError as e:
            sys.exit(f"{s['id']}: ElevenLabs returned {e.code}: {e.read()[:300].decode(errors='replace')}")
        path = os.path.join(out, f"{s['id']}.mp3")
        open(path, "wb").write(audio)
        print(f"{s['id']}: {len(audio) // 1024} KB -> {os.path.relpath(path, ROOT)}", flush=True)
    print("\nNext: python build.py && npx hyperframes render -o flood-os-curriculum.mp4"
          "\n  or, without re-rendering: python voiceover/mux.py flood-os-curriculum.mp4")


if __name__ == "__main__":
    main()

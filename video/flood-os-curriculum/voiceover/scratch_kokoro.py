"""Scratch voiceover with local Kokoro TTS (stand-in until ElevenLabs runs).
Usage: python scratch_kokoro.py <kokoro.onnx> <voices.bin> [voice]"""
import json, os, sys
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__))
script = json.load(open(os.path.join(HERE, "..", "script.json")))
k = Kokoro(sys.argv[1], sys.argv[2])
voice = sys.argv[3] if len(sys.argv) > 3 else "am_michael"
out = os.path.join(HERE, "..", "assets", "vo")
os.makedirs(out, exist_ok=True)
for s in script["scenes"]:
    samples, sr = k.create(s["vo"], voice=voice, speed=1.0, lang="en-us")
    sf.write(os.path.join(out, f"{s['id']}.wav"), samples, sr)
    print(s["id"], round(len(samples) / sr, 2), flush=True)

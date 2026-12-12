"""Lay new narration (assets/vo/<scene>.mp3) onto an already-rendered video, no re-render.

    python voiceover/mux.py <rendered.mp4> [out.mp4]

Each line starts where timing.json put the original line. A line longer than its
slot is sped up (at most 1.15x); if it still will not fit, re-run build.py and
re-render instead so the scenes re-time to the new read. Needs ffmpeg/ffprobe.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MAX_TEMPO = 1.15


def length(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", p]))


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else src.replace(".mp4", "-elevenlabs.mp4")
    tm = json.load(open(os.path.join(ROOT, "timing.json")))
    inputs, chains, labels = ["-i", src], [], []
    for k, s in enumerate(tm["scenes"]):
        vo = os.path.join(ROOT, "assets", "vo", f"{s['id']}.mp3")
        if not os.path.exists(vo):
            sys.exit(f"missing {vo}: run voiceover/elevenlabs.py first")
        slot = s["dur"] - tm["lead"] - 0.35
        n = length(vo)
        tempo = 1.0 if n <= slot else n / slot
        if tempo > MAX_TEMPO:
            sys.exit(f"{s['id']}: new line is {n:.1f}s for a {slot:.1f}s slot. "
                     "Run `python build.py` and re-render so the cut re-times.")
        start_ms = int(round((s["start"] + tm["lead"]) * 1000))
        inputs += ["-i", vo]
        chains.append(f"[{k + 1}:a]atempo={tempo:.4f},adelay={start_ms}|{start_ms},apad[a{k}]")
        labels.append(f"[a{k}]")
        flag = f"  (sped up {tempo:.2f}x)" if tempo > 1 else ""
        print(f"{s['id']:<14} {n:5.1f}s in {slot:5.1f}s slot{flag}")
    graph = ";".join(chains) + f";{''.join(labels)}amix=inputs={len(labels)}:normalize=0,loudnorm=I=-16:TP=-1.5[vo]"
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", graph,
                           "-map", "0:v", "-map", "[vo]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                           "-t", str(tm["total"]), dst])
    print("wrote", dst)


if __name__ == "__main__":
    main()

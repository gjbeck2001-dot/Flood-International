#!/usr/bin/env python3
"""Cut assets/vo/full-take.mp3 into one <scene>.mp3 per scene, using assets/vo/take.json.

One take read end to end sounds more natural than eleven separate ones, so the
narration is generated in a single pass and split at the pauses between scenes.
Also evens the level out to about -16 LUFS and writes cues.json for build.py.
"""
import json, os, re, subprocess

VO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "vo")
SRC = os.path.join(VO, "full-take.mp3")
take = json.load(open(os.path.join(VO, "take.json")))["scenes"]

err = subprocess.run(["ffmpeg", "-hide_banner", "-i", SRC, "-af", "ebur128", "-f", "null", "-"],
                     capture_output=True, text=True, check=True).stderr
lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", err)[-1])
gain = -16.0 - lufs

ids, cues = list(take), {}
for i, sid in enumerate(ids):
    a, b = take[sid]["span"]
    # keep a little air around the words, never past the middle of the pause
    lo = max(0.0, a - 0.12, (take[ids[i - 1]]["span"][1] + a) / 2 if i else 0.0)
    hi = b + 0.25 if i == len(ids) - 1 else min(b + 0.25, (b + take[ids[i + 1]]["span"][0]) / 2)
    d = hi - lo
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", SRC, "-af",
                    f"atrim={lo:.3f}:{hi:.3f},asetpts=PTS-STARTPTS,volume={gain:.2f}dB,alimiter=limit=0.84:level=false,"
                    f"afade=t=in:d=0.02,afade=t=out:st={d - 0.06:.3f}:d=0.06",
                    "-ar", "44100", "-ac", "1", "-b:a", "192k", os.path.join(VO, f"{sid}.mp3")], check=True)
    # length as build.py will measure it (mp3 padding makes it a little longer than the cut)
    mp3_len = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                             "-of", "csv=p=0", os.path.join(VO, f"{sid}.mp3")]))
    cues[sid] = {"len": round(mp3_len, 3), "at": {k: round(t - lo, 3) for k, t in take[sid]["cues"].items()}}
json.dump(cues, open(os.path.join(VO, "cues.json"), "w"), indent=1)
print(f"{len(ids)} clips written, source {lufs} LUFS, gain {gain:+.1f} dB")

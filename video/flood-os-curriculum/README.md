# Flood OS — The Curriculum (explainer video)

~2:40, 1920×1080. Explains how the Flood OS playbook becomes a five-module curriculum
for people learning to build AI systems, workflows and skills.

| Layer | Tool | Where |
|---|---|---|
| 3D stills | Blender 5.3 (Cycles), scripted | `blender/scenes.py` → `assets/renders/*.png` |
| Label positions | Blender camera projection | `blender/anchors_extra.py` → `assets/renders/anchors_extra.json` |
| Script + on-screen copy | — | `script.json` (edit words here) |
| Motion + layout | HyperFrames (HTML + GSAP) | `build.py` + `styles.css` → `index.html` |
| Voice | ElevenLabs | `voiceover/elevenlabs.py` → `assets/vo/*.mp3` |

`assets/vo/*.scratch.mp3` is a **scratch voice** (local Kokoro TTS) so the cut has timing and audio
today. ElevenLabs replaces it.

## Put the ElevenLabs voice on it

```bash
cd video/flood-os-curriculum
npm install                                   # HyperFrames CLI (Node 22+, ffmpeg, Chrome)
export ELEVENLABS_API_KEY=...                 # never commit this
python3 voiceover/elevenlabs.py               # default narrator; add --voice <id> for your own voice
npm run render                                # re-times scenes to the new read, renders the MP4
```

No Node? `python3 voiceover/mux.py flood-os-curriculum.mp4` drops the ElevenLabs lines onto the
existing render (ffmpeg only). It refuses if a line runs too long for its scene.

## Change things

- **Words:** edit `script.json`, regenerate the voice, `npm run render`.
- **Look of a 3D scene:** edit its function in `blender/scenes.py`, then
  `python scenes.py s05_filter` (needs `pip install bpy` on Python 3.13) and
  `python anchors_extra.py` if objects moved.
- **Preview in the browser:** `npm run preview`.

The `video/` folder is excluded from the website deploy (`.vercelignore`).

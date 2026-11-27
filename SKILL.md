---
name: maya-effects-reels
description: >-
  Makes Indian-mythology story videos in the shadow-box folk-puppet stage style, 9:16 Shorts/Reels or 16:9
  long form: flat Pattachitra / Tholu-bommalata cut-out puppets with pin joints and control rods, hanging
  sun / moon / clouds on strings, warm backlight glow, rim glow, soft cast shadows, haze and dust, word-by-word
  small-caps captions (Cinzel, white / cyan / grey), dissolves, a light-slit reveal and a red-curtain close.
  Every rule is measured from 20 reference Shorts (references/STYLE_BIBLE.md). The user always brings their own
  voice-over; the skill writes the script (if asked), plans the scenes, shows a storyboard of real frames and
  renders only after the user approves it. Free and local (HyperFrames, whisper, ffmpeg), macOS and Windows.
  Use for "/maya-effects-reels", "Maya Effects style", "puppet mythology short", "shadow puppet stage story",
  "folk puppet video", or when the user gives a mythology topic, script or voice-over and wants this look.
---

# Puppet-stage mythology videos

`SKILL_DIR` = the folder this file is in. Run every script with any Python 3.9+, the same way on macOS and Windows:
`python "SKILL_DIR/scripts/mreel.py" <command> …` (use `python3` on macOS if `python` is missing).

Assume the user is a beginner:
- In one or two plain sentences, say what each step does and what happens next.
- Always give full paths.
- Never leave them guessing what you need from them.

## Hard rules
1. **The voice is always the user's own recording.** Never generate a voice and never spend effort on voice work. With no recording yet, build and check the animation silently; re-time it once the recording arrives.
2. **Storyboard first, render last.** After every build, run `mreel.py storyboard`, show the image and table, and **stop**. Run `mreel.py approve` only after the user says OK, then `mreel.py render`. The render command refuses without an approval of the current scene.
3. Free and local only: no paid APIs, no cloud render, no credits. `.hyperframes/credit-limit.json` stays `{"credits": 0}`.
4. Genre only:
   - Never name or imitate the reference channel in anything public: captions, titles, end card, description.
   - Never reuse its art, scripts or end card.
   - Never feed its frames to `puppetize.py`.
   - The CTA is the user's own channel.

## Step 0: setup check (first time on a computer)
`python SKILL_DIR/scripts/mreel.py setup`. It prints READY / MISSING for:
- the Python venv
- Node.js 22+
- ffmpeg
- transcription (whisper.cpp if present, else faster-whisper)

What to do with the result:
- **All READY:** say so in one line.
- **Python part missing:** tell them it needs about 600 MB and ask "Can I install it now?". Only after a yes, run `mreel.py setup --install`.
- **Node or ffmpeg missing:** they need a system install. Show the exact command the table prints:
  - macOS: `brew install node@22 ffmpeg`
  - Windows: `winget install OpenJS.NodeJS Gyan.FFmpeg`

  Ask them to run it, then check again.

## Step 1: the start questions (one message)
Copy `references/start_questions.md`. It asks:
1. story (topic, script, or voice-over file)
2. language
3. aspect ratio (9:16 / 16:9 / both)
4. length
5. channel name for the CTA
6. their own character drawings (optional)

Use the defaults for anything they skip and say which.

## Step 2: walkthrough (tell the user where they are: "Step 2 of 6: script")
| # | You do | The user does |
|---|---|---|
| 1 | `mreel.py init PROJECT --aspect 9:16` (a folder they choose; for "both", make two projects from one plan, see `references/scene_planning.md`) | — |
| 2 | **Script:** if they gave only a topic, write it (`references/STYLE_BIBLE.md` §6: paradox hook ≤ 4 s → fast story → "but…" twist at 60–80 % → one-line moral → CTA). Word count = length × 2 (≈124 words/min). Wait for OK. | approve the script, record the voice-over |
| 3 | **Voice:** `mreel.py transcribe PROJECT VOICE_FILE --lang hi`, then read `work/lines.txt` + `work/words_index.txt`. No voice yet: skip and continue silently. | send the file path |
| 4 | **Plan:** write `PROJECT/plan.json`: caption cards (one short phrase each, `w` = word range) and shots with full sets (`references/scene_planning.md`), then `mreel.py build PROJECT` | — |
| 5 | **Storyboard:** `mreel.py storyboard PROJECT` → show `work/storyboard/storyboard.png` and paste `storyboard.md`. Ask: "OK to render, or what should change?" **Stop here.** | approve or give notes |
| 6 | Notes → edit `plan.json` → build → storyboard again. On OK: `mreel.py approve PROJECT` → `mreel.py render PROJECT` → `mreel.py score PROJECT <mp4>` → give the MP4 path. | watch the video |

Optional live preview at any time: `mreel.py preview PROJECT` (browser, no render).

If this machine has **VideoHub** (MCP `videohub`), also run `hub_live` on `PROJECT/comp` so they can leave notes on frames. It never replaces the storyboard OK.

## What the build does
- **`build_scene.py`** (plan → `comp/scene.json`):
  - karaoke caption timing: the spoken word is cyan `#A0F4E1`, said words white `#FAFBFB`, upcoming grey `#A3A09C`; Cinzel 700, 49 px, +3 px
  - auto camera: 2.3 %/s push + ~110 px/s rise or sink
  - auto joins: cut, or a 12-frame dissolve on every 3rd join
  - the red-curtain outro
  - a 9:16 layout mapped onto 16:9
- **`make_sfx.py` + `mix_audio.py`** (only when the voice exists):
  - synthesized clacks, swishes, chimes, slit whoosh, curtain swoosh and drum swell
  - a tanpura-style drone bed under the voice
  - master at −14 LUFS
- **`new_reel.py`:** the HyperFrames composition, with the canvas engine `stage_engine.js` at 1080×1920 or 1920×1080.
- **`storyboard.py`:** real frames, one per shot, with a no-render snapshot.
- **`score_render.py`:** grades the frames or the MP4 against the measured ranges (light, vignette, captions, outline width, pacing, loudness).

Engine items, scene keys and puppet joints are in `references/scene_planning.md`. Every measured number is in `references/STYLE_BIBLE.md`.

## Known limits (say them, don't hide them)
- The procedural puppets are simpler than hand-drawn art. For hero characters, use the user's drawings via `puppetize.py`.
- 16:9 uses the same measured look, but the references are all 9:16, so 16:9 caption placement and pacing are defaults [D].
- Shadow offset, rod width, swing angles and parallax are estimates or defaults [E/D].
- Windows support: the scripts are pure Python + Node + ffmpeg with no bash. Tested on macOS. On Windows, run the setup check first.

# Maya-Effect-AST: puppet-stage mythology video skill

An AI-agent skill for **Claude Code**, **Antigravity** and **Gemini CLI**, on **macOS and Windows**. It turns your mythology story and your own voice-over into a shadow-box folk-puppet video, in **9:16** (Shorts/Reels) or **16:9** (YouTube):

- **Stage:** jointed cut-out puppets on rods, hanging sun, moon and clouds, warm backlight, haze and dust.
- **Captions:** word-by-word small caps.
- **Joins and ending:** dissolves, a light-slit reveal and a curtain close.
- **Sound:** sound effects and a drone bed under your voice.

Free and local: no API keys, no credits. The look follows numbers measured frame by frame from 20 reference Shorts (`references/STYLE_BIBLE.md`).

## Install (once)

1. Get the code (private repo: sign in to GitHub first):

       git clone https://github.com/growithAST/Maya-Effect-AST.git
       cd Maya-Effect-AST

2. Add it to your AI tools:

       python install.py            # Claude Code + Gemini CLI + Antigravity
       python install.py claude     # or only one: claude | gemini | antigravity
       python install.py --to PATH  # any other skills folder

   On Windows, `install.py` copies the folder. On macOS it links it, so `git pull` updates every tool.

3. Check the tools (the AI can do this for you):

       python scripts/mreel.py setup            # what's missing
       python scripts/mreel.py setup --install  # installs the Python part (~600 MB)

   System tools, if the check says MISSING:

   | | macOS | Windows |
   |---|---|---|
   | Node.js 22+ | `brew install node@22` | `winget install OpenJS.NodeJS` |
   | ffmpeg | `brew install ffmpeg` | `winget install Gyan.FFmpeg` |

## Use

Open your AI tool and say **"make a Maya Effects style puppet mythology video"**, or type `/maya-effects-reels`. It will:

1. Ask six questions in one message: story, language, 9:16 / 16:9 / both, length, channel name, your drawings.
2. Write or check the script. **You record the voice-over yourself.**
3. Transcribe your voice and plan every scene.
4. **Show you a storyboard of real frames and wait for your OK.**
5. Render the MP4 only after you approve. It refuses to render an unapproved storyboard.

Without a voice yet, it builds and shows the animation silently, then re-times everything when your recording arrives.

## Commands (what the AI runs)

    python scripts/mreel.py init PROJECT --aspect 9:16|16:9
    python scripts/mreel.py transcribe PROJECT my_voice.m4a --lang hi
    python scripts/mreel.py build PROJECT
    python scripts/mreel.py storyboard PROJECT
    python scripts/mreel.py approve PROJECT     # only after you said OK
    python scripts/mreel.py render PROJECT
    python scripts/mreel.py score PROJECT video.mp4

Example plan: `examples/neelkanth/`.

## Credits and licences
- Cinzel font: SIL Open Font License (`fonts/OFL.txt`).
- GSAP: the free GSAP licence.
- All sound effects and music are synthesized by `scripts/make_sfx.py` (no samples).
- The reference videos are not included and are not used as assets.

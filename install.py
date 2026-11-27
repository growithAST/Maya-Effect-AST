#!/usr/bin/env python3
"""Install this skill for your AI coding tool(s). macOS / Windows / Linux.

  python install.py                 # Claude Code + Gemini CLI + Antigravity (all three)
  python install.py claude          # only one: claude | gemini | antigravity
  python install.py --to PATH       # any other skills folder your tool reads

Copies the skill folder (Windows) or links it (macOS/Linux, so `git pull` updates every tool) into:
  claude       ~/.claude/skills/maya-effects-reels
  gemini       ~/.gemini/skills/maya-effects-reels
  antigravity  ~/.gemini/config/skills/maya-effects-reels   (where Antigravity keeps skills next to its mcp_config.json)
If your version of a tool reads skills from another folder, use --to with that folder.
Then run the setup check:  python scripts/mreel.py setup
"""
import os, platform, shutil, sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
NAME = 'maya-effects-reels'
HOME = Path.home()
TARGETS = {'claude': HOME / '.claude' / 'skills', 'gemini': HOME / '.gemini' / 'skills',
           'antigravity': HOME / '.gemini' / 'config' / 'skills'}


def place(parent):
    parent = Path(parent).expanduser(); parent.mkdir(parents=True, exist_ok=True)
    dst = parent / NAME
    if dst.resolve() == SRC:
        print('already here:', dst); return
    if dst.is_symlink() or dst.is_file():
        dst.unlink()
    elif dst.exists():
        shutil.rmtree(dst)
    if platform.system() == 'Windows':
        shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns('.git', '__pycache__'))
        print('copied ->', dst)
    else:
        os.symlink(SRC, dst, target_is_directory=True); print('linked ->', dst)


args = sys.argv[1:]
if '--to' in args:
    place(args[args.index('--to') + 1])
else:
    for k in (args or list(TARGETS)):
        place(TARGETS[k])
print('\nNext: python scripts/mreel.py setup   (then ask your AI: "make a Maya Effects style puppet mythology video")')

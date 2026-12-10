# Low-poly cast: a free skill for Claude Code

Frozen, faceted low-poly people for 3D documentaries, built in Blender from Python, and a character sheet to show
them. It's the cast of a 3D documentary Claude made with Blender ("How Lamborghini was born"), as a module you can
drop into any Blender scene. Made by [FreshStack](https://freshstack.ai).

AI is bad at realistic people and at making them move. So these people don't move: every scene is a frozen moment
and the camera does the moving. And they aren't realistic: each one is about 1,200 flat facets, coloured per face,
which Claude builds entirely in code, with no textures, and which looks finished under warm light.

![The six characters](sheet/low-poly-cast_page-1_cast.png)

## What's inside

- `scripts/lowpoly_cast.py`: the figure builder. Six ready characters (a man in a suit, a seated boss in dark
  glasses, a mechanic, a soldier with a kitbag, an engineer in a lab coat, a designer) and one function for new ones:
  seven poses, seated or standing, leaning, colours, hair, a cap, glasses, a tie, a long coat, a kitbag.
- `scripts/render_cast.py`: renders a character sheet (front, side and back of every figure, labelled) and one
  transparent PNG per figure and view, including a three-quarter hero.
- `sheet/`: the finished character sheet from the video, as two PNG pages and a PDF.
- `SKILL.md`: how Claude uses it, the arguments, and the lighting and posing rules from the film.

## What you need

- [Blender](https://www.blender.org) 4.2 or newer (tested on 5.2). No add-ons, no packages, no textures.
- [Claude Code](https://claude.com/claude-code), to have Claude build the scenes. Claude can run Blender headless
  from the terminal, or drive the open Blender through a Blender MCP.

## Install

In the Claude Code app, paste this:

> Install this skill and set it up from its README: https://github.com/kelano86/low-poly-cast

Or install it yourself:

```bash
git clone https://github.com/kelano86/low-poly-cast ~/.claude/skills/low-poly-cast
```

Then ask Claude for it in plain words: "render the low-poly cast's character sheet", or "put the boss and the
suit in my Blender scene, arguing across a desk".

To render the sheet yourself:

```bash
blender -b --factory-startup -P scripts/render_cast.py -- out
```

About 25 seconds on a recent GPU.

## Use it in your own script

```python
import sys
sys.path.insert(0, "path/to/low-poly-cast/scripts")
import lowpoly_cast as lc

lc.make("suit", x=0.0, y=0.0, h=1.75, face=3.14)
lc.make("mechanic", x=-1.0, y=0.0, h=1.75, coat=(0.30, 0.10, 0.08))
lc.figure("reporter", 2.0, 0.0, h=1.75, pose="walk", coat=(0.22, 0.20, 0.17), shirt=lc.WHITE,
          tie=(0.05, 0.08, 0.20), hair=(0.20, 0.12, 0.05), hair_style="swept", seed=31)
```

Every argument is in `SKILL.md`.

## What it doesn't do

- No rig and no animation: the figures are frozen by design.
- Every preset is a man in 1950s and 60s work clothes. Long hair, skirts and dresses aren't drawn yet.

## Licence

MIT. The character sheet images in `sheet/` are free to use too.

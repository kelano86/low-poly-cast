---
name: low-poly-cast
description: Build frozen, faceted low-poly people in Blender from Python, in the style of the 3D documentary "How Lamborghini was born", and render a character sheet of them (front, side, back and a three-quarter hero, labelled, plus transparent PNGs). Six ready characters (a man in a suit, a seated boss in dark glasses, a mechanic, a soldier with a kitbag, an engineer in a lab coat, a designer) and one function for new ones (pose, colours, hair, cap, glasses, tie, lab coat, seated). Use when someone wants low-poly characters, people for a 3D documentary or a Blender scene, a character sheet or turnaround, "make the people look less ugly", or to run the free low-poly cast skill from the video.
---

# Low-poly cast

AI is bad at realistic people and at making them move. So these people don't move: every scene is a frozen
moment, and the camera does all the moving. And they aren't realistic: each one is a few hundred flat facets,
coloured per face, which Claude can build entirely in code and which looks finished under warm light.

This is the cast from the documentary "How Lamborghini was born" (FreshStack, December 2026), as a module you can
drop into any Blender scene.

## What you need

- Blender 4.2 or newer (tested on 5.2). Nothing else: no add-ons, no textures, no packages.
- To drive Blender from Claude: either run scripts headless (`blender -b -P script.py`) or connect Blender to Claude
  with a Blender MCP and run the same Python inside the open file.

## 1. See the cast

```bash
blender -b --factory-startup -P scripts/render_cast.py -- out
```

About 25 seconds on a recent GPU. It writes:

- `out/sheet.png`: every character front, side and back, labelled.
- `out/<label>_front.png`, `_side.png`, `_back.png`, `_hero.png`: one transparent PNG per character and view (the hero
  is a three-quarter view), ready for a page, a thumbnail or a style reference for an image model.

`sheet/` in this skill holds the finished character sheet from the video, as PNGs and a PDF.

## 2. Put people in your scene

```python
import sys
sys.path.insert(0, r"path/to/low-poly-cast/scripts")
import lowpoly_cast as lc

lc.make("suit", x=0.0, y=0.0, h=1.75, face=3.14)          # a preset, turned to face +y
lc.make("boss", x=1.2, y=0.4, h=1.75)                       # seated presets bring their own stool
lc.make("mechanic", x=-1.0, y=0.0, h=1.75, coat=(0.30, 0.10, 0.08))   # any argument overrides the preset
```

- **Units.** Each figure is drawn 1 tall and scaled by `h`. In a tabletop world (the film's Italy is a table) the
  people were `h=0.035` to `0.04`.
- **Facing.** A figure faces -y with `face=0`; `face` turns it round z, in radians.
- **Colours** are Blender's linear RGB, 0 to 1. Dark suits stay above about 0.03, or they go flat black.
- Every figure is one mesh object (plus a frame and lens object for glasses, parented to it), with one shared
  material, `vcol`, that reads the per-face colours.

The presets (`lc.PRESETS`):

| Name | What it is |
|---|---|
| `suit` | Standing in a brown suit, arguing with both hands out |
| `boss` | Seated in a black suit and dark glasses, brushing you off with one hand |
| `mechanic` | Navy overalls, both hands on the job |
| `soldier` | Walking home in olive, side cap, kitbag on the shoulder |
| `engineer` | White lab coat to the knee, leaning over a drawing table |
| `designer` | Brown jacket and tie, leaning in to look |

## 3. Make a new character

Call `figure()` directly, or `make()` with a preset and overrides:

```python
lc.figure("reporter", 2.0, 0.0, h=1.75, pose="walk", coat=(0.22, 0.20, 0.17), shirt=lc.WHITE,
          tie=(0.05, 0.08, 0.20), hair=(0.20, 0.12, 0.05), hair_style="swept", seed=31)
```

| Argument | Values |
|---|---|
| `pose` | `stand`, `walk`, `bag` (one hand on a shoulder bag), `gesture` (both hands out), `brush` (one hand up), `lean`, `work` (hands forward, low) |
| `seated` | `True` drops the body onto a seat at 0.27 of the height (`make()` adds the stool) |
| `lean` | Tips the upper body forward, in radians (0.30 over a table) |
| `coat`, `legs`, `shoes` | Jacket, trousers, shoes; `legs` defaults to a darker coat |
| `shirt`, `tie` | A shirt front and collar, a tie; leave `tie` out for an open collar |
| `long_coat` | A coat to the knee (lab coat, overcoat) |
| `hair`, `hair_style` | Colour; `short`, `swept` or `bald` |
| `cap`, `bag`, `glasses` | A side cap, a kitbag on the shoulder, heavy dark glasses |
| `skin` | Skin colour; defaults to a warm tan |
| `seed` | Varies the facet shading and small jitters, so two people in the same clothes don't look cloned |

A new pose is two arms in `lc.POSES`: for each arm the elbow, the wrist and the palm's facing axis (or `None`), in
figure units with the shoulder at x = ±0.118, z 0.775. Add it, then render the sheet and look at it from the side,
where bad elbows show.

## The look that makes them work

From the film.

- **Light them warm and low.** A low warm key from the front side, a cool fill from the other side, a warm rim from
  behind. Flat or overhead light makes facets read as a cheap game.
- **AgX, Medium High Contrast** in Colour Management. Standard view washes the facets out.
- **Freeze them.** Pose each person mid-action (arguing, pointing, carrying), never standing straight with arms
  down, and move the camera instead. A still figure in a moving shot reads as a diorama; a twitching one reads as
  broken.
- **Keep faces at a documentary distance.** In an extreme close-up the facets turn blocky: cut to an object or a
  hand instead.
- **Same height for everyone** unless the story says otherwise, and stand them on the ground (check the shoes touch).
- **Look at every render.** Render the sheet after any change and look at all three views before using a character
  in a shot.

## What it doesn't do

- No rig and no animation: the figures are frozen by design. For moving characters, use a rigged model.
- Every preset is a man in 1950s and 60s work clothes. Long hair, skirts and dresses aren't drawn yet.
- No hands with props: a prop goes in the scene beside the hand.

MIT licence.

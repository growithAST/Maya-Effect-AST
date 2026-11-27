# Planning shots and sets (plan.json)

## Rhythm (measured, bible §3)
- A new visual change every **~2.6 s**, and never more than **~7 s** without one. A change can be a cut, a dissolve, a figure that rises or fades in, a pose swap, or a prop dropping in.
- Joins:
  - cuts ≈ 63 %, dissolves ≈ 37 % (12 frames = 0.4 s)
  - one **slit** reveal (`"in": "slit"`) at a turning point (optional)
  - always a **red-curtain close** at the end (`outro: true`)
- Inside a shot, keep the camera moving: the default is a 2.3 %/s push with a slow rise or sink. Point `cam` up at the hanging sun or moon, or down to the floor, for tilt beats.
- Caption cards: one short phrase (2–5 words) per Hindi phrase, `w: [i0, i1)` into `words.tsv`. `keys` only cue a soft chime; the caption colour always follows the spoken word.
- `capY` = caption centre: use 300–600 when the sky is free, 1200–1450 when the action is high.
- **Clear band:** keep 60 px above and below the caption centre free of any hanging piece, face or prop (≈ 520 px wide around x 540). Move the prop or the caption; never letter over a face.

## Fill every set: 6–15 pieces in four layers
| Layer | z | Pieces |
|---|---|---|
| back | 0 | `mountain`, `palace`, `arch`, `floorstrip` (grass / hills), `waves` far row |
| hanging | 1 | `sun`, `moon`, `cloud` ×1–3, `star` ×2–6, `diya` (all `hang: true`) |
| mid | 2–4 | `puppet` / `naga` / `cutout` characters, `tree`, `palm`, `hut`, `trishul`, `bow` |
| front | 5 | `waves` near row, `fire`, `diya`, `lotus` |

The most common sets in the references:
- **night:** indigo sky, crescent moon, stars, palms, a hut
- **amber cloth:** hanging sun + clouds, grass strip
- **sea:** teal, scalloped dotted waves, serpent
- **palace:** arches and window with the night inside
- **void:** black with a single glowing figure
- **ember:** fire and dark clouds

## Puppet acting
- Gesture = 1–2 joint keys per phrase. Swing 20–60°, ease sine, hold 0.5–1.5 s.
- Arms: 0° hangs down; −40…−100 reaches forward; −140…−160 raises the arm to the face or overhead.
- Entrances: `enter: "rise"` for heroes, `"drop"` for gods or objects from the sky, a fade-in for spirits.
- Same character in later shots: reuse the same `params` + `seed`.

## Check before building
Make a list of shot start times. Then:
- No gap between visual changes > 7 s.
- Every card has a picture that matches its words.
- The last ~3 s are the curtain + CTA card ("Subscribe to Grow With AST").

## Both ratios from one plan
Write the plan in 9:16 coordinates (1080×1920, `"layout": "9:16"`). Then make two projects:
1. `init P9 --aspect 9:16`
2. `init P16 --aspect 16:9`

Copy the same `plan.json` into both, and set `"aspect": "16:9"` in P16's. `build_scene.py` maps the layout onto 1920×1080:
- x spread ×1.6 around the centre
- y ×0.5625
- scale ×0.61
- caption y ×0.5625

Check the 16:9 storyboard: wide frames usually want 1–2 extra side pieces (trees, palaces) so the edges aren't empty. For a 16:9-only video, write the plan in 1920×1080 coordinates with `"layout": "16:9"`.

## Engine reference (scene.json / plan shots)
**Item types:**
- figures: `puppet`, `naga`
- sky and weather: `sun`, `moon`, `star`, `cloud`, `fire`, `diya`
- scenery: `palm`, `tree`, `hut`, `mountain`, `arch`, `palace`, `waves`, `lotus`, `egg`, `floorstrip`
- weapons: `bow`, `trishul`
- the user's art: `cutout` (from `puppetize.py`)

**Common item keys:**
- placement: `x`, `y` (feet / base point), `scale`, `rot`, `flip`, `z` (0 back … 5 front; also sets parallax)
- appearance: `in`, `out`, `fadeIn`, `fadeOut`, `enter: rise | drop`, `bob`, `noShadow`, `front`
- hanging: `hang`, `strings: [dx…]`, `swayDeg`, `swayT`
- other: `seed`, `params`, `anim: [{t, …}]`

**Puppet `params`:**
- colours: `skin`, `cloth`, `cloth2`, `band`, `hair`, `jewel`, `sash`
- `crown`: mukut | jata | tiara
- flags: `female`, `beard`, `feather`, `moon`

**Puppet joints in `anim`:** `torso`, `head`, `shF`, `elF`, `shB`, `elB`, `hipF`, `knF`, `hipB`, `knB` (degrees).
- Other prop params: `naga` takes `params.color/hood/heads/dot`; `cloud`/`mountain`/`waves`/`tree`/`palace` take `params.color`.

**Shot keys:**
- `card` (start at that caption card), `sky`: amber | night | sea | dusk | ember | void
- `floorY`, `glowX`, `glowY`, `glowR`, `glowA`, `glowColor`, `fog`, `capY`, `stars`
- `cam: {from: [x, y, zoom], to: […]}`
- `in`: cut | dissolve | slit | fade, with `inDur`

**Plan keys:** `aspect`, `layout`, `outro`, `intro_curtain`, `voice`, `words_tsv`, `cards[]` (`text`, `w` | `from`/`to`, `y`, `keys`), `shots[]`, `style` (override engine defaults).

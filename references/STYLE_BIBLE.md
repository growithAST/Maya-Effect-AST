# Puppet-stage mythology Shorts: measured style bible

Measured 2026-11-27 from 20 reference Shorts (115 K–3.8 M views, 1080×1920, 30 fps; 47.9–173.8 s, median 102 s).
The clips and the full output are kept outside the skill, for study only:
`09_Videos/maya effects skill/referance/` (clips) and `…/analysis/` (per-video CSV/JSON, sheets, stills).
Numbers marked **[M]** are measured. **[E]** means estimated by eye from stills (no reliable automatic measure).
**[D]** marks a default we chose. "p10–p90" is the spread across videos.

**Genre only.** Never name the reference channel in anything public. Never reuse its characters, art, titles, scripts, end card or channel line.

**Outlier.** Video 06 is a different format: a 3D pop-up paper map on a table, filmed with a real camera. It is left out of every rule below.

---

## 0. The style in 12 lines
1. A dark shadow-box puppet stage: a backdrop cloth, a flat dark floor, a warm backlight glow behind the action and a heavy vignette. **There are no wooden pillars or proscenium in any video.**
2. Flat folk cut-out puppets (Pattachitra / Tholu-bommalata feel): side-profile faces, almond eyes, ear discs and crowns. They have brass pin joints, thin control rods running down from the hands, and strings above the sun, moon, clouds and stars.
3. Every cut-out has a warm rim glow and a soft larger shadow on the cloth behind it. A haze veils the whole frame.
4. The voice-over is Hindi (19 of 20), dense (median 124 words/min) and starts within 0.12 s.
5. Captions are **English translations**, one short phrase per card, in **Cinzel Bold 49 px +3 px tracking**, centred. Words already spoken are white `#FAFBFB`, the word being spoken is cyan `#A0F4E1`, upcoming words are grey `#A3A09C`.
6. Cards move with the layout: mostly in the upper sky (y 300–600), else above the floor (y 1200–1450).
7. A visual change (cut, dissolve or in-set swap) comes every 2.6 s (median). The longest stretch without one is 7.4 s (median).
8. Joins: hard cuts 24 and dissolves 14 per video (medians); dissolves last 12 frames. A "light slit" reveal appears once in 7 of 20 videos.
9. The camera never rests: still in only 1.1 % of seconds. Median pan is 111 px/s and median zoom 2.3 %/s, mostly slow rises and sinks.
10. Puppets swing on their joints. Hanging pieces sway like pendulums, and the dust motes drift.
11. The bed is a low, continuous score about 21 dB under the voice, with ~7 soft hits per minute in the pauses. The master is −13.2 LUFS with a −0.3 dBTP peak.
12. The story runs as a paradox hook, then the story, then a twist, then a one-line moral. A red curtain then closes on the follow line (14 of 20 videos).

---

## 1. Stage and lighting (1080×1920)

### 1.1 Frame layout [M]
| Thing | Value | Source |
|---|---|---|
| Floor line (strongest horizontal step, lower half) | median y **1366** (p10–p90 1324–1505) | `stage.py`, 1 frame/s |
| Flat floor below the line | darker, plain, no planks; rods cross it | grids, all 19 |
| Backdrop types seen | warm amber cloth, night indigo with stars + crescent moon, teal sea with scalloped dotted waves, dusk orange, black "void" | grids |
| Side pillars / proscenium | **none** (0 of 19). The red curtain only appears in the outro, plus once at the start of 12 | grids + `aggregate.py` |

### 1.2 Light [M]
| Thing | Value |
|---|---|
| Glow centre (brightest area of the mean frame) | x **538** (484–605), y **1054** (884–1228) |
| Vignette, corner ÷ centre luma | **0.232** (0.221–0.287) |
| Radial falloff (video 01, luma by tenths of the half-diagonal) | 129 / 125 / 119 / 111 / 97 / 77 / 59 / 46 / 35 / 29 |
| Lamp flicker (detrended luma std in near-static stretches) | **0.022 L\*** (0.014–0.044): no visible flicker. The glow is steady; only small diyas flicker. |
| Mean L\* (whole frame) | 23.2–32.7 (p10–p90) |
| Mean saturation | 0.33–0.46 |
| Band colours, mean frame of 01 (top → bottom) | `#372F26` `#675B46` `#887A5A` `#746A4D` `#3E382A` |

Palettes for all 20 are in `analysis/sheets/all_palettes.png`. The dominant cluster is dark warm brown-black `#1B170D`–`#3D3025`. Accents are ochre `#936E47`, terracotta red `#601F21`–`#802A22`, sage `#777E5B`, teal `#4A6E6A`, slate blue `#3E4450`, and cream highlights `#A79D7E`–`#AFA890`.

### 1.3 Rim glow and cast shadow
- **Rim glow [M]:** the luma excess outside light cut-outs vs the background ring is **+24** at 0–8 px (p10–p90 10–43) and **+8** at 32–64 px. In other words, a warm halo that halves within ~25 px. Engine: two `shadowBlur` passes (16 px and 54 px) in `rgba(255,222,150,.5)`.
- **Cast shadow on the cloth [E]:** a soft, slightly larger dark copy of each piece, offset up and to the right (about +34, −26 px), blurred ~26 px at ~20 % opacity. It is clearest in 01 (the snake pair) and 14 (the silhouettes). There is no reliable automatic measure, so these engine values were tuned by eye.
- **Haze:** the whole frame sits under a light veil (low contrast). Engine: 10 % veil of the scene's mid-sky colour plus three drifting soft light blobs.
- **Dust motes [E]:** 30–60 small warm specks (1–4 px) drifting slowly upward and twinkling; they are visible in most night and void scenes. Engine: 46 seeded motes rising at 8–30 px/s.

## 2. Puppets and props

### 2.1 Linework [M] (`artmeasure.py`, 7 stills per video, skeleton width of dark contour lines)
- Outer contour: **5.5 px** (p90 of stroke widths, videos 4.6–5.7 px), colour near-black brown `#2A2018`.
- Inner decorative lines: **~2 px** (p25–p50).
- Fills are flat, with no gradients except the glow. Borders carry rows of small cream dots (r 2–3 px).

### 2.2 Joints, rods, strings
- **Pin joints [M]:** circle radius **~5 px** at the shoulder, elbow, wrist, hip, knee and neck, and on every serpent segment. They have a light/gold fill with a dark ring (Hough median 6, but it also hits ear discs). Engine: r 4.2 + 1.6 ring.
- **Control rods [E]:** thin straight sticks (~3–4 px, tan `#9C8A66`) from each hand down past the bottom edge, slightly splayed. They are visible in almost every puppet shot.
- **Strings [E]:** 1–2 px dark lines from the top edge to the sun, moon, clouds, stars and hanging lamps. Clouds hang on two strings.

### 2.3 Construction vocabulary (seen across the 19)
- **Faces:** strict side profile, a long nose, an almond eye with a dark pupil, a bold brow, an ear disc with a red centre and a drop earring, and a tilak.
- **Crowns:** stacked mukut tiers with jewel dots, a jata topknot with a crescent moon, and a tiara.
- **Bodies:** pale grey-white, blue or ochre skin. Gods wear a sash; women wear a sari with a dotted border and a long braid.
- **Serpents:** chains of rounded segments with pins; hoods are fans of 3–7 heads with dotted spines.
- **Nature:** trees and palms with dotted leaves and orange fruit; thatched huts; white-grey triangle mountains; scalloped dotted waves; spiky bronze suns with ring patterns; cream crescent moons; grey scalloped clouds with dashed lines; gold 5-point stars.
- **Architecture and props:** palace arches and windows framing the night sky, lotus thrones, a golden patterned egg, fire made of layered triangles, bows, trishuls, chakras and chariots.
- **Silhouettes:** all-black cut-outs used for armies and crowds, which sometimes dissolve into the coloured versions.

## 3. Motion and camera

### 3.1 Camera [M] (`analyze.py` similarity track, px at 1080 wide, per-second medians)
| Measure | Median | p10–p90 |
|---|---|---|
| Pan speed | **111 px/s** | 68–169 |
| Zoom speed | **2.3 %/s** | 1.5–3.4 |
| Seconds with the camera near still | **1.1 %** | 0–6 % |
| Frames where the image moves down (camera rises / tilts up) | 47 % | 39–63 % |
| Frames where the image moves up (camera sinks) | 32 % | 22–42 % |

Long vertical moves (≥ 8 frames > 6 px/frame) happen 10.5 times per video (median). The eye check found them all **inside** a shot (tilts up to the hanging sun and clouds, or down to the floor), not joins.

### 3.2 Puppet motion [E]
- **Limbs:** rotate about their pins with sine ease, swinging 20–60° per gesture and holding 0.5–1.5 s.
- **Idle life:** a small arm sway (±3°) and a head nod (±1°) on a 2.4–3.7 s cycle.
- **Hanging pieces:** pendulum sway of ±2°, period ~3.2 s.
- **Entrances:** figures rise from below (the puppeteer lifts them), drop in, fade in place, or swap pose with a hard cut (`element_pop`).

### 3.3 Joins [M] (`joins.py`, detector + eye check)
| Kind | Per video (median, p10–p90) | Length |
|---|---|---|
| Hard cut | **24** (12–43) | 1 frame |
| Dissolve | **14** (6–19) | **12 frames** (8–15) |
| Light-slit reveal | 1 in 7 of 20 videos | ~35 frames: a cut to a black stage, a bright vertical slit that widens (dark phase 8–12 frames), then a pull-back |
| Red-curtain close (outro) | 14 of 20 videos | ~1.4 s, then the follow line |
| Fade through black | 0 | — |

**Eye check:** 44 candidates in videos 01 and 14 (`references/data/transitions_verified.csv`):
- 28 of 38 hard/dissolve candidates are scene joins (precision 0.74). The other 10 are in-set changes: an element dissolving in place, a pose or figure pop, or a silhouette morphing to colour.
- All 7 long vertical/horizontal moves are camera moves, not joins.

So "visual change events" = hard + dissolve candidates:
- **23 per minute** (p10–p90 8.6–30.9), i.e. one every **2.6 s** (1.8–3.9).
- Longest gap without a change: **7.4 s** (5.2–25.7).

## 4. Captions [M] (`capscan.py` at 0.5 s on all 20, frame-level on 01)
| Spec | Value |
|---|---|
| Font | **Cinzel** (OFL), weight **700**. Lowercase renders as small caps. Pixel-overlap IoU against the reference crop is 0.781, vs 0.42 for Cormorant SC, 0.39 for Marcellus SC and 0.33 for Cinzel Decorative (`analysis/stills/font_overlay.png`). |
| Size / tracking | **49 px**, **+3 px**. Measured glyph-box height is 36 px (all 20 videos). |
| Fill states | past `#FAFBFB`, active `#A0F4E1`, upcoming `#A3A09C` (medians over 20 videos) |
| Outline and shadow | thin dark outline (~2–3 px) plus a soft dark shadow down-right (~3–4 px) |
| Lines | always **one** line, centred at x 539; median width 503–595 px; 2–5 words |
| Vertical position | **moves per card**. Card centres: 26 % in 200–400, 19 % in 400–600, 13 % in 600–800, 13 % in 1200–1400, 15 % in 1400–1600. Median 642, p10–p90 298–1439. |
| On screen | 84–91 % of the runtime |
| Card length | 1.2 s median at frame level (01); 2.0 s median at 0.5 s sampling (800 cards) |
| Karaoke timing (01, frame level) | The card appears with its first word already cyan and the rest grey. Each word turns cyan while spoken, then white. The full line holds white 0.3–0.5 s. Then 0.1–0.25 s blank before the next card. |
| Key words | **none persist.** At frame level, cards end with 0 cyan pixels: 01 (all cards), 03 (11 of 13), 11 (8 of 13). The rest end while the last word is still active. Only the word being spoken is cyan. |
| Language | English translation of the Hindi VO, so word times are spread across the Hindi phrase, not matched word for word |

## 5. Voice, music and sound [M] (`audiostats.py`, whisper-cli large-v3-turbo, ffmpeg ebur128)
| Measure | Median | p10–p90 |
|---|---|---|
| Integrated loudness | **−13.2 LUFS** | −13.5 to −12.9 |
| True peak | −0.3 dBFS | −0.4 to −0.2 |
| LRA | 3.5 LU | 2.4–4.9 |
| Speech rate (Hindi words/min) | **124** | 89–136 |
| First word | 0.12 s | 0.04–0.16 |
| Voice minus bed (speech RMS − pause RMS) | **20.7 dB** | 17.5–23.5 |
| Bed spectral centroid in pauses | 1407 Hz | 1173–1923 |
| Transient hits inside pauses | 7.2 / min | 1.5–11.0 |

What the spectrum shows (01): a strong continuous low end under everything (a score or drone bed), short tonal bell-like lines around 600–700 Hz, and no long silences.

**Inferred SFX:** soft knocks or clacks on joins, bells on reveals, whooshes on the slit and curtain, and a low swell at the moral. The clips can't be listened to here, so these are inferred from onsets and spectra.

Our default master is **−14 LUFS / −1 dBTP** (project rule). Pass `--lufs -13.2` to match the references exactly.

## 6. Story [M from transcripts and titles]
- **Hook (first sentence, ≤ 4 s): a paradox or a hidden fact.** Examples: "Even death could not reach Rama…", "Lakshmana never slept for 14 years…", "The golden Lanka never belonged to Ravana", "Every ant in this line was once Indra". Two of 20 open on a Sanskrit shloka.
- **Body:** the story told fast in short clauses, one picture per clause. Names are introduced with relationships ("Kadru's thousand serpent sons…").
- **Twist:** "but…" or "yet…" around 60–80 % of the runtime.
- **Moral:** one quotable line. For example, "God did not come late; the call came late."
- **CTA:** "for more such stories, follow …" over the closing curtain, 3–5 s. **Ours:** "ऐसी ही और कहानियों के लिए Grow With AST को सब्सक्राइब करें और बेल दबाएं" (project CTA rule).
- **Titles:** the English paradox sentence itself, sometimes with an emoji or a Hindi half.

## 7. Detector honesty
- `joins.py`:
  - Hard/dissolve precision against eye labels is 0.74 for scene joins and 1.0 for "visual change events".
  - `pull_*` candidates are camera moves (7/7).
  - The slit detector found 7 events; 3 were confirmed by eye (01, 03, 14).
- `capscan.py`: finds a caption in 84–92 % of samples. It misses cards over very bright props.
- `artmeasure.py`: stroke widths are solid. Pin radius is noisy (ear discs and dots also match).
- Not measurable automatically (marked [E]): shadow offset and blur, rod and string widths, exact puppet swing angles.

## 8. Not measured / defaults [D]
- **Parallax between layers:** the camera track is one global similarity per frame, so layer parallax was not separated. Engine default: z 0 (back) moves 8 % less than the camera, z 5 (front) 12 % more.
- **Eye-checked joins:** only 2 of 20 videos (01, 14) have eye labels in `transitions_verified.csv`; the other 18 are detector-only (`transitions_detected.csv` in the analysis folder).
- **Sound:** not listened to. The SFX types in §5 are inferred from onsets and spectra.

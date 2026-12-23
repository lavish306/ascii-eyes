# Private input evaluation

## Independent photograph workflow

**Current coverage: one supplied close-up, no additional people, no full-face
photographs.** No cross-person result is available. The existing reference in
the inbox is a control. Keep its subject code `reference` for any derivatives.

`reference-01/001` completed validation, cascade detection (weaker margin
3.58), paired landmark checks, static rendering, motion, encoding and full
decode. The trial matched the standalone CLI video byte-for-byte. The right
brow reaches the frame boundary and the softer outer corner remains uncertain.
The sampled partial blink and reflections remain readable. Normal-speed
human acceptance is pending. No failed real-photo cases in this one-case
batch; there is no estimate of cross-person reliability.

1. Use only consented still JPG, PNG or WebP photos. Place them in
   `runtime/evaluation/inbox/full-face/` or `runtime/evaluation/inbox/close-up/`.
   These labels describe the source, not a detector override. Create the
   folders if absent. Use anonymous filenames.
2. Beside `p01.jpg`, create `p01.jpg.json` with the following structure. Confirm
   consent only when the person has authorised this local processing. Reuse
   the same anonymous subject code for all images of one person. Enter relevant
   characteristics manually; leave unknown values unspecified.

```json
{
  "consent": true,
  "subject": "p01",
  "characteristics": {
    "eye_shape": "almond", "lids": "visible crease",
    "brows": "dense", "lashes": "short", "glasses": true,
    "makeup": "none", "lighting": "window light", "contrast": "low",
    "roll": "slight", "skin_tone": "unspecified"
  }
}
```

3. From the project root, run sequentially with fresh labels:

```powershell
.\.venv\Scripts\python -m scripts.evaluate approved-01
.\.venv\Scripts\python -m scripts.evaluate trial-01 --precision
```

4. Look in `runtime/evaluation/runs/<label>/index.json`. Match cases across
   runs by input SHA-256 in `NNN/report.json`. Count unique consented subject
   codes separately from photographs. Deduplicate matching files. Never infer
   subject identity from an image. Record rejections in the denominator.
5. Compare `overview.png`, then inspect `upright.png`, `landmarks.png` (cyan
   eye boxes, yellow lids, green iris, orange brows, white crop), `crop.png`
   and `static.png` at native size. Confirm placement against the source.
   Reject clipped or misregistered contours even after successful detection.
6. Check `trajectory.png` and `trajectory.csv` for both opening profiles.
   These are commanded horizontal offsets projected into output pixels,
   not independently tracked pupil measurements. Inspect `decoded/contact.png`,
   each shot sheet, decoded PNGs and `decoded/ffprobe.json`. Watch `portrait.mp4`
   at 1× for coordination, reflection stability, blink distortion, glyph
   shimmer and the final hold. Playback example:

```powershell
.\runtime\ffplay.exe -autoexit -noframedrop runtime/evaluation/runs/trial-01/001/portrait.mp4
```

7. Enter pass, fail or uncertain with notes in the private `review.json`.
   Leave unobserved criteria unreviewed. A verified movie stays pending until
   a viewer explicitly accepts it. `report.json` records settings, input
   characteristics, geometry, stage results, warnings, elapsed time and
   failures. Missing consent stops before decoding. Rejected samples retain
   evidence only through the last completed step. A technical failure needs
   diagnosis separately from a poor source. Compare visual acceptance by
   framing and characteristics; do not draw conclusions from sparse groups.

The ignored `runtime/` tree contains personal material including original
input copies, metadata and geometry. No automatic deletion: remove the
relevant inbox files, sidecars and run directories after authorised review.
Do not publish the soundtrack, movies or private reports.

## Historical transformations of the same source

One consented two-eye close-up, **zero independent full faces**. Four positive
stress cases and one negative crop came from the same JPEG. The results say
little about other people. No external photographs were sourced. The private
`runtime/private-reference/variants.png` contains photographic overlays and
ASCII samples in the row order below, excluding the rejected crop.

|Input|Weaker cascade margin|Crop|
|---|---:|---|
|Original|3.58|right edge|
|Contrast ×0.68, offset +12|3.80|right edge|
|Half resolution|3.93|right edge|
|Horizontal reflection|3.32|left edge|
|5° rotation about centre|4.05|right edge|
|Single-eye crop|no pair|rejected|

Five paired detections used the cascade followed by a padded landmark pass.
The score is a classifier margin, not a probability of correct landmark
placement. Direct face detections expose no numeric score in this pipeline.
Both iris centres fell inside the visible dark disks. The model locates the
iris; it does not independently fit a pupil or measure reflection accuracy.
The softer eye has less distinct lashes and a less certain outer corner.
In the dimmed sample the pupil boundary is especially hard to distinguish.
The half-size input retains the bright reflections but loses fine lash detail.
Mirroring reverses the size asymmetry; rotation brings the iris centres
closer to level. The crop touches a source edge in all five cases; hair and
some brow context end at the frame. Neither eye is cut through.

The original received full video evaluation. For each derived case the
glance, partial blink and late correction were rendered individually (61,
108, 243). Both eyes remain legible and the partial blink covers the upper
iris. These stills do not test temporal stability or independent video
exports. Synthetic tests vary aperture and iris radius independently.

Remaining assumptions: roughly frontal open eyes, modest roll, sufficient
contrast, one plausible pair, a crop width up to 2.12 times eye separation
and a nominal 56% eye line. The close-up detector still uses a fixed range
of box sizes and padding ratios. Lid curves assume single-valued upper and
lower margins. Motion uses a 2D approximation; oblique gaze, glare, glasses,
heavy makeup, occlusion and unusual lash or eye shapes remain unvalidated.
The 45-source-pixel minimum eye width and travel limits are conservative
heuristics. Test each new consented input through the entire video pipeline,
including rejected inputs, before relaxing them. No cross-person success
rate or public readiness can be inferred here.

# Testing the renderer with private photos

I use [`scripts/evaluate.py`](scripts/evaluate.py) to compare two motion
profiles on the same photos. This test covers the nine-second sequence.
It needs the [local setup](WEB.md#run-locally) and the private reference
audio for video encoding. The public repository doesn't include that audio.

## Prepare the photos

Only use JPG, PNG or WebP photos with the person's permission for local
processing. Use anonymous filenames. Create these folders as needed:

- `runtime/evaluation/inbox/full-face/`
- `runtime/evaluation/inbox/close-up/`

The folders describe the framing. They don't change how detection works.
For `p01.jpg`, save the following as `p01.jpg.json` beside the photo.
Set `consent` to `true` only with permission. The script checks this before
decoding. Use the same anonymous code for every photo of one person.
Use `reference` for variations of the original test photo.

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

Enter characteristics by hand. Leave unknown values unspecified.
Never infer someone's identity from a photo.

## Run the comparison

Run these commands one at a time from the project root. Use new labels
for each run.

```powershell
.\.venv\Scripts\python -m scripts.evaluate approved-01
.\.venv\Scripts\python -m scripts.evaluate trial-01 --precision
```

Open `runtime/evaluation/runs/<label>/index.json`. Each numbered folder
has a `report.json` with settings, measurements, timing, warnings and any
failure. Match photos across runs by SHA-256. Count duplicate files once,
count people separately and include rejected photos in the totals.

## Review each result

1. Start with `overview.png`. Compare `upright.png`, `landmarks.png`,
   `crop.png` and `static.png` at full size. In the overlay, cyan marks
   the eye boxes, yellow the lids, green the irises, orange the brows and
   white the crop. Reject clipped or misplaced contours even if detection passed.
2. Compare `trajectory.png` and `trajectory.csv`. They show the horizontal
   shifts the renderer requested in output pixels. They don't track pupils.
3. Check `decoded/contact.png`, the shot sheets, decoded frames and
   `decoded/ffprobe.json`. Watch `portrait.mp4` at normal speed. Look for
   eyes moving out of sync, shifting reflections, a distorted blink, flickering
   characters or movement during the final hold.

```powershell
.\runtime\ffplay.exe -autoexit -noframedrop runtime/evaluation/runs/trial-01/001/portrait.mp4
```

Record `pass`, `fail` or `uncertain` with notes in `review.json`. Leave
anything you didn't check as `unreviewed`. A successful decode still needs
visual review. For rejected photos, inspect the last completed step.
Report software failures separately from problems with the photo.

**Delete private files after review.** Git ignores `runtime/`, but the
script doesn't clean it up. Remove the photos, JSON files and run folders.
Never publish private photos, soundtracks, videos or reports.

## What I tested

I tested one close-up and five variations of that same photo. This doesn't
measure how often detection works on different people or full faces.

| Input | Weaker eye's cascade margin | Crop |
| --- | ---: | --- |
| Original | 3.58 | Right edge |
| Contrast ×0.68, offset +12 | 3.80 | Right edge |
| Half resolution | 3.93 | Right edge |
| Mirrored | 3.32 | Left edge |
| Rotated 5° | 4.05 | Right edge |
| Single-eye crop | No pair | Rejected |

The margin is a classifier score, not a probability. Direct face detection
doesn't return a score here. The model locates the iris but doesn't measure
the pupil or reflections separately.

The original video matched the command-line render byte for byte. The
crop reached the brow without cutting either eye. For the four accepted
variations I checked frames 61, 108 and 243. Those stills show the glance,
partial blink and late correction, but can't show flicker over time.

The renderer expects one roughly frontal pair of open eyes, modest tilt
and enough contrast. It uses a 45-pixel minimum eye width, a crop up to
2.12 times the eye separation and a nominal 56% eye line. Before relaxing
the crop or motion limits, test full videos across different people,
lighting, angles, glasses and obstructions. Include previously rejected inputs.

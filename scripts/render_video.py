import argparse
import json
from pathlib import Path
from time import perf_counter

import cv2

from backend.app.config import Problem
from backend.app.pipeline import make_video


def main():
    parser = argparse.ArgumentParser(description="Create a verified 15-second ASCII portrait")
    parser.add_argument("--reference-edit", action="store_true", help="Original nine seconds without formation")
    parser.add_argument("--no-formation", action="store_true")
    parser.add_argument("photo", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--silent", action="store_true")
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--attention", action="store_true", help="Earlier gaze experiment")
    profiles.add_argument("--precision", action="store_true", help="Opening only; retain approved ending")
    args = parser.parse_args()
    cv2.setNumThreads(2)
    start = perf_counter()
    try:
        result = make_video(args.photo, args.output, attention=args.attention, precision=args.precision,
                            audio=not args.silent,extended=not args.reference_edit,
                            formation=not (args.no_formation or args.reference_edit))
    except Problem as exc:
        parser.exit(2, f"{exc.code}: {exc}\n")
    except (OSError, RuntimeError, cv2.error):
        parser.exit(2, "Processing failed. Check model, local tools and disk space.\n")
    print(result.detector, "five shots with gaze" if result.gaze_supported else "limited motion: no reliable lids")
    print(f"Verified in {perf_counter()-start:.2f} seconds")
    print(json.dumps(result.verification, indent=2))


if __name__ == "__main__":
    main()

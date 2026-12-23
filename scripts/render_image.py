import argparse
from pathlib import Path

import cv2

from backend.app.config import Problem, Theme
from backend.app.detection import detect
from backend.app.enhancement import enhance
from backend.app.geometry import compose
from backend.app.ingest import load
from backend.app.rendering import render


def run(path: Path, output: Path, theme: Theme) -> str:
    if output.suffix.lower() != ".png" or output.exists():
        raise Problem("output", "Choose a new PNG output path.")
    source = load(path)
    scene = compose(source, detect(source))
    result = render(enhance(scene), theme)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        result.save(stream, format="PNG")
    return scene.pair.method


def main():
    parser = argparse.ArgumentParser(description="ASCII EYES · render a single photograph")
    parser.add_argument("photo", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--font", default=Theme.font)
    parser.add_argument("--columns", type=int, default=Theme.columns)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    try:
        method = run(args.photo, args.output, Theme(args.font, args.columns))
    except Problem as exc:
        parser.exit(2, f"{exc.code}: {exc}\n")
    except (OSError, RuntimeError, cv2.error):
        parser.exit(2, "processing: Check model installation and output permissions.\n")
    print(f"PNG saved · 1920×1080 · detector: {method}")


if __name__ == "__main__":
    main()

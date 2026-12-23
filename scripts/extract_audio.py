import argparse
from pathlib import Path

from backend.app.config import Problem
from backend.app.media import extract, validate_audio


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Install or verify the original AAC master")
    parser.add_argument("source", type=Path)
    try:
        path = extract(parser.parse_args().source)
        print(path)
        print(validate_audio(path))
    except (Problem, OSError) as exc:
        parser.exit(2, f"Audio setup failed: {exc}\n")

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Iterator

from PIL import Image

from .animation import Motion
from .assembly import assemble
from .edit import SHOTS, timeline
from .config import FRAMES, EXPORT_FRAMES, EXPORT_SECONDS, SECONDS, Problem
from .detection import detect
from .enhancement import enhance
from .geometry import compose
from .ingest import load
from .rendering import History, render
from .video import encode, encode_assembled


@dataclass(frozen=True)
class Result:
    detector: str
    gaze_supported: bool
    verification: dict


def poses(extended=False, **profile):
    """Resample each shot between its exact endpoints; blink in real time."""
    total = EXPORT_FRAMES if extended else FRAMES
    for number,shot in enumerate(SHOTS):
        first = round(shot.start*total/FRAMES)
        length = round(shot.stop*total/FRAMES)-first
        span = shot.stop-shot.start-1
        for local in range(length):
            index = shot.start + local*span/(length-1) if extended else shot.start+local
            pose = timeline(index, **profile)
            if extended and number==2:
                offset = local-(length-span-1)//2
                blink = timeline(shot.start+max(0,min(span,offset)), **profile)
                pose = replace(pose,blink=blink.blink,response=blink.response,lift=blink.lift)
            yield pose


def frames(motion: Motion, *, attention=False, precision=False, extended=False, formation=False) -> Iterator[Image.Image]:
    previous = None
    for index,pose in enumerate(poses(extended,attention=attention,precision=precision)):
        if previous != pose.shot:
            history = History()
            previous = pose.shot
        phase = min(1,index/30) if formation else 1
        yield render(motion.at(pose), history=history, exposure=pose.exposure,formation=phase)


def validate_motion(scene, motion):
    if scene.padded:
        raise Problem("geometry", "Include more space above the brows and below the eyes.")
    if min(e.width for e in scene.pair.eyes) < 45:
        raise Problem("geometry", "Use a higher resolution photo or move closer to the camera.")
    if not motion.lids or any(l.limit < .01*l.span for l in motion.lids):
        raise Problem("geometry", "Use a sharper, front-facing photo with both eyes open, "
                      "visible irises and more space around the brows and cheeks.")


def make_video(photo: Path, output: Path, *, attention: bool = False, precision: bool = False,
               audio=True, track=None, progress=None, consume=False, extended=True, formation=True) -> Result:
    def report(stage, count=0):
        if progress:
            progress(stage,count)
    report("checking")
    source = load(photo)
    if consume:
        photo.unlink()
    report("detecting")
    pair = detect(source)
    report("composing")
    scene = compose(source, pair)
    motion = Motion(enhance(scene), scene.crop_eyes)
    validate_motion(scene, motion)
    def sequence(images,offset=0):
        for i, image in enumerate(images,offset+1):
            yield image
            if i % 5 == 0:
                report("rendering",i)
    report("animating")
    if extended and formation:
        opening = timeline(0)
        planes = motion.at(opening)
        first = render(planes,history=History(),exposure=opening.exposure)
        original = frames(motion,attention=attention,precision=precision)
        info = encode_assembled(sequence(assemble(planes,first)),
                                sequence(original,EXPORT_FRAMES-FRAMES),output,
                                audio=audio,track=track,progress=progress)
        return Result(scene.pair.method,True,info)
    images = frames(motion,attention=attention,precision=precision,extended=extended,formation=formation)
    return Result(scene.pair.method, True, encode(sequence(images), output, audio=audio,
                                                 track=track, progress=progress,
                                                 seconds=EXPORT_SECONDS if extended else SECONDS))

from dataclasses import replace
from hashlib import sha256
from itertools import combinations
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

from .config import MODEL, MODEL_HASH, Problem
from .geometry import Eye, Pair, plausible
from .ingest import Source


def face(rgb: np.ndarray, scale: float, offset: int = 0) -> Pair | None:
    if not MODEL.is_file() or sha256(MODEL.read_bytes()).hexdigest() != MODEL_HASH:
        raise Problem("model", "Install the verified Face Landmarker task (see README).")
    vision = mp.tasks.vision
    options = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
        num_faces=2, min_face_detection_confidence=.65, min_face_presence_confidence=.65)
    with vision.FaceLandmarker.create_from_options(options) as model:
        faces = model.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)).face_landmarks
    if len(faces) > 1:
        raise Problem("multiple", "Choose a photograph with one face.")
    if not faces:
        return None
    h, w = rgb.shape[:2]
    pts = [((p.x * w - offset) / scale, (p.y * h - offset) / scale) for p in faces[0]]

    def eye(lid, brow, iris):
        a, b = np.array(pts[lid[0]]), np.array(pts[lid[8]])
        return Eye(tuple((a + b) / 2), float(np.linalg.norm(b - a)),
                   tuple(pts[i] for i in lid), tuple(pts[i] for i in brow),
                   tuple(pts[i] for i in range(iris, iris + 5)))

    left = eye([33,246,161,160,159,158,157,173,133,155,154,153,145,144,163,7],
               [70,63,105,66,107], 468)
    right = eye([362,398,384,385,386,387,388,466,263,249,390,373,374,380,381,382],
                [336,296,334,293,300], 473)
    if plausible(left, right):
        return Pair("face", (left, right))
    return None


def closeup(rgb: np.ndarray, scale: float) -> Pair:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    pad = w // 6
    gray = cv2.GaussianBlur(gray, (0, 0), max(.6, w / 460))
    gray = cv2.copyMakeBorder(gray, 0, 0, pad, pad, cv2.BORDER_REPLICATE)
    gray = cv2.equalizeHist(gray)
    size = max(24, w // 8)
    for name in ("eye_tree_eyeglasses", "eye"):
        path = Path(cv2.data.haarcascades) / f"haarcascade_{name}.xml"
        classifier = cv2.CascadeClassifier(str(path))
        if classifier.empty():
            raise Problem("cascade", "Reinstall OpenCV cascade data.")
        boxes, _, weights = classifier.detectMultiScale3(
            gray, 1.05, 5, minSize=(size, size), outputRejectLevels=True)
        candidates = []
        for (x, y, side, _), score in zip(boxes, weights):
            cx, cy = x - pad + side / 2, y + side / 2
            if score >= 1 and 0 < cx < w and .15 * h < cy < .85 * h:
                candidates.append((Eye((cx / scale, cy / scale), side / scale), float(score)))
        pairs = []
        for (a, sa), (b, sb) in combinations(sorted(candidates, key=lambda c: c[0].center), 2):
            distance = (b.center[0] - a.center[0]) * scale
            if .28 * w <= distance <= .8 * w and plausible(a, b):
                pairs.append(Pair("cascade", (a, b), min(sa, sb)))
        if len(pairs) == 1:
            return pairs[0]
        if pairs:
            break
    raise Problem("no_pair", "Couldn't clearly detect both eyes. Try a closer, clearer photograph.")


def detect(source: Source) -> Pair:
    scale = min(1., 960 / max(source.rgb.shape[:2]))
    rgb = cv2.resize(source.rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    direct = face(rgb, scale)
    if direct:
        return direct
    coarse = closeup(rgb, scale)
    # Retry the mesh with extra detector context only. Never render padding or
    # accept extrapolated contours outside the observed image.
    h, w = rgb.shape[:2]
    pad = w // 8
    margin = round(w * .31)
    padded = cv2.copyMakeBorder(rgb, pad, margin, pad, margin, cv2.BORDER_REPLICATE)
    mesh = face(padded, scale, pad)
    if not mesh:
        # Edge replication can extend a close-up's hair across the detector
        # context. A neutral margin is used only for this last mesh attempt.
        neutral = cv2.copyMakeBorder(rgb,pad,margin,pad,margin,cv2.BORDER_CONSTANT,
                                     value=(127,127,127))
        mesh = face(neutral,scale,pad)
        if mesh:
            observed=[]
            for eye in mesh.eyes:
                brow=tuple(p for p in eye.brow if 0 <= p[0]*scale < w)
                if len(brow)<3:
                    return coarse
                observed.append(replace(eye,brow=brow))
            mesh=replace(mesh,eyes=tuple(observed))
    if mesh:
        for box, eye in zip(coarse.eyes, mesh.eyes):
            if (np.linalg.norm(np.subtract(box.center, eye.center)) > box.width * .28
                    or not .55 < eye.width / box.width < 1.4
                    or any(not (0 <= x*scale < w and 0 <= y*scale < h)
                           for x, y in eye.lid + eye.brow + eye.iris)):
                return coarse
        return Pair("cascade", mesh.eyes, coarse.confidence)
    return coarse

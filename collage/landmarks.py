"""Detect face landmarks for every photo in collage/src and save them to landmarks.json.

Usage: python3 collage/landmarks.py MODEL.task
"""
import json
import sys
from pathlib import Path

import mediapipe as mp
import numpy as np
from PIL import Image, ImageOps

HERE = Path(__file__).parent
SRC = HERE / "src"

# MediaPipe face-mesh indices (subject's right eye = image left in a frontal shot)
R_EYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
L_EYE = [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]
R_BROW = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
L_BROW = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
NOSE_TIP, CHIN, FOREHEAD = 1, 152, 10


def load(path):
    return ImageOps.exif_transpose(Image.open(path)).convert("RGB")


def main(model):
    opts = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=model), num_faces=1)
    out = {}
    with mp.tasks.vision.FaceLandmarker.create_from_options(opts) as det:
        for p in sorted(SRC.glob("*.jpg")):
            im = load(p)
            w, h = im.size
            res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(im)))
            if not res.face_landmarks:
                print(p.name, "NO FACE")
                continue
            pts = np.array([[l.x * w, l.y * h] for l in res.face_landmarks[0]])
            out[p.stem] = {
                "size": [w, h],
                "r_eye": pts[R_EYE].tolist(), "l_eye": pts[L_EYE].tolist(),
                "r_brow": pts[R_BROW].tolist(), "l_brow": pts[L_BROW].tolist(),
                "nose": pts[NOSE_TIP].tolist(), "chin": pts[CHIN].tolist(),
                "forehead": pts[FOREHEAD].tolist(),
                "all": pts.tolist(),
            }
            print(p.name, (w, h), "nose", pts[NOSE_TIP].round(), "chin", pts[CHIN].round())
    (HERE / "landmarks.json").write_text(json.dumps(out))


if __name__ == "__main__":
    main(sys.argv[1])

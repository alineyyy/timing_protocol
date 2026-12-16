"""
Prepare the RADIATE faces for delay_task.py (run once).

Reads the neutral closed-mouth (*_NC.bmp) black-and-white photos straight from
RADIATE_BMP.zip, then for each face:
  0. aligns it to the average face (shift + scale, found by template matching on
     the eyes-to-mouth region), because head size and position in the photos are
     only roughly standardized: without this, a fixed oval cuts some mouths,
  1. applies one fixed oval mask (the same for all photos) that removes the white
     wall and the white scarf,
  2. sets the mean luminance and RMS contrast inside the oval to the same target,
  3. fills everything outside the oval with the background gray,
  4. crops a square around the oval and saves an 8-bit grayscale PNG.

Outputs:
  stimuli/faces_radiate/<ID>_NC.png    the processed faces
  stimuli/faces_radiate_check/         check images:
      overlay_aligned.png    mean of all aligned photos with the oval drawn on it
      overlay_processed.png  mean of all processed faces
      sheet.png              all processed faces in a grid

Usage:  python prepare_faces.py [path/to/RADIATE_BMP.zip]
"""
import io
import os
import re
import sys
import zipfile

import cv2
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ZIP_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "RADIATE_BMP.zip")
OUT_DIR = os.path.join(HERE, "stimuli", "faces_radiate")
CHECK_DIR = os.path.join(HERE, "stimuli", "faces_radiate_check")

# Alignment: the template is this region (y0, y1, x0, x1) of the average face
TEMPLATE_BOX = (150, 330, 145, 305)
SCALES = np.linspace(0.8, 1.2, 17)  # face scales tried
N_ALIGN_ITER = 3                    # re-align to the new average this many times

# Oval mask, in pixels of the aligned 450 x 450 photos (chosen from overlay_aligned.png)
OVAL_CX, OVAL_CY = 225, 258    # centre
OVAL_RX, OVAL_RY = 94, 132     # half-width, half-height
FEATHER_PX = 6                 # soft edge width (cosine ramp inside the oval)
CROP_MARGIN_PX = 6             # gray margin around the oval in the saved square

# Luminance targets (0..255). BG_GRAY must match BG_COLOR = [0, 0, 0] in delay_task.py
BG_GRAY = 127.5
TARGET_MEAN = BG_GRAY          # mean inside the oval = background, so the face edge has no mean step
CONTRAST = 0.43               # RMS contrast (std / mean) inside the oval; = CHECKER_CONTRAST in delay_task.py
TARGET_RMS = CONTRAST * TARGET_MEAN  # RMS (std) inside the oval, in 0..255 units; None = median of the raw faces


def load_faces(zip_path):
    pat = re.compile(r"RADIATE_450_BW_BMP/.*/([A-Z]{2}\d+)_NC\.bmp$")
    faces = {}
    with zipfile.ZipFile(zip_path) as z:
        for n in sorted(z.namelist()):
            m = pat.search(n)
            if m and not n.startswith("__MACOSX"):
                faces[m.group(1)] = np.asarray(Image.open(io.BytesIO(z.read(n))).convert("L"), float)
    return faces


def align_to(faces, ref):
    """Shift and scale each face so its eyes-to-mouth region matches ref."""
    y0, y1, x0, x1 = TEMPLATE_BOX
    tmpl = ref[y0:y1, x0:x1].astype(np.float32)
    tcx, tcy = (x0 + x1) / 2, (y0 + y1) / 2
    out, info = {}, {}
    for fid, a in faces.items():
        a32 = a.astype(np.float32)
        best = (-2.0, None, None, None)
        for s in SCALES:
            t = cv2.resize(tmpl, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            _, score, _, loc = cv2.minMaxLoc(cv2.matchTemplate(a32, t, cv2.TM_CCOEFF_NORMED))
            if score > best[0]:
                best = (score, s, loc, t.shape)
        score, s, (lx, ly), (th, tw) = best
        cx, cy = lx + tw / 2, ly + th / 2                       # face centre in this photo
        M = np.float32([[1 / s, 0, tcx - cx / s], [0, 1 / s, tcy - cy / s]])
        out[fid] = cv2.warpAffine(a32, M, a.shape[::-1], flags=cv2.INTER_LINEAR,
                                  borderValue=255).astype(float)  # outside = white wall
        info[fid] = (score, s)
    return out, info


def oval_mask(shape):
    yy, xx = np.mgrid[:shape[0], :shape[1]]
    r = np.sqrt(((xx - OVAL_CX) / OVAL_RX) ** 2 + ((yy - OVAL_CY) / OVAL_RY) ** 2)
    f = FEATHER_PX / min(OVAL_RX, OVAL_RY)                     # feather in units of r
    t = np.clip((1.0 - r) / f, 0.0, 1.0)                       # 0 at the edge, 1 inside the ramp
    soft = 0.5 - 0.5 * np.cos(np.pi * t)
    return soft, r <= 1.0 - f                                  # soft weights, fully-inside core


def main():
    faces = load_faces(ZIP_PATH)
    if not faces:
        sys.exit(f"No RADIATE_450_BW_BMP/*_NC.bmp found in {ZIP_PATH}")
    shape = next(iter(faces.values())).shape
    ref = np.mean(list(faces.values()), axis=0)
    for _ in range(N_ALIGN_ITER):
        aligned, info = align_to(faces, ref)
        ref = np.mean(list(aligned.values()), axis=0)
    faces = aligned
    scores = np.array([v[0] for v in info.values()])
    scales = np.array([v[1] for v in info.values()])
    soft, core = oval_mask(shape)

    raw_rms = np.array([a[core].std() for a in faces.values()])
    target_rms = TARGET_RMS if TARGET_RMS is not None else float(np.median(raw_rms))

    h = OVAL_RY + CROP_MARGIN_PX
    box = (OVAL_CX - h, OVAL_CY - h, OVAL_CX + h, OVAL_CY + h)  # square crop around the oval

    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(CHECK_DIR, exist_ok=True)
    processed, clipped = [], []
    for fid, a in faces.items():
        z = (a - a[core].mean()) / a[core].std()               # stats from the fully-inside region
        # clipping to 0..255 lowers the RMS and shifts the mean: adjust gain and offset until
        # the clipped face has exactly the target mean and RMS
        gain, offset = target_rms, TARGET_MEAN
        for _ in range(50):
            v = np.clip(offset + gain * z[core], 0, 255)
            gain *= target_rms / v.std()
            offset += TARGET_MEAN - v.mean()
        img = offset + gain * z
        img = BG_GRAY + soft * (img - BG_GRAY)                 # blend into the background gray
        clipped.append(np.mean((img[core] < 0) | (img[core] > 255)))
        img8 = np.clip(np.round(img), 0, 255).astype(np.uint8)
        out = Image.fromarray(img8).crop(box)
        out.save(os.path.join(OUT_DIR, f"{fid}_NC.png"))
        processed.append(np.asarray(out, float))

    # check images
    raw_mean = np.mean(list(faces.values()), axis=0)
    im = Image.fromarray(raw_mean.astype(np.uint8)).convert("RGB")
    ImageDraw.Draw(im).ellipse((OVAL_CX - OVAL_RX, OVAL_CY - OVAL_RY, OVAL_CX + OVAL_RX, OVAL_CY + OVAL_RY),
                               outline=(255, 0, 0), width=2)
    im.save(os.path.join(CHECK_DIR, "overlay_aligned.png"))
    Image.fromarray(np.mean(processed, axis=0).astype(np.uint8)).save(os.path.join(CHECK_DIR, "overlay_processed.png"))

    side, ncol = processed[0].shape[0], 12
    nrow = int(np.ceil(len(processed) / ncol))
    sheet = Image.new("L", (ncol * side, nrow * side), int(BG_GRAY))
    for i, p in enumerate(processed):
        sheet.paste(Image.fromarray(p.astype(np.uint8)), ((i % ncol) * side, (i // ncol) * side))
    sheet.save(os.path.join(CHECK_DIR, "sheet.png"))

    final = np.array([[p[core[box[1]:box[3], box[0]:box[2]]].mean(), p[core[box[1]:box[3], box[0]:box[2]]].std()]
                      for p in processed])
    print(f"{len(faces)} faces -> {OUT_DIR}  ({side} x {side} px)")
    print(f"alignment: match score {scores.min():.2f}-{scores.max():.2f} (1 = perfect), "
          f"face scale {scales.min():.2f}-{scales.max():.2f}")
    print(f"raw RMS inside oval: {raw_rms.min():.1f}-{raw_rms.max():.1f}, target RMS {target_rms:.1f}, "
          f"target mean {TARGET_MEAN:.1f}")
    print(f"after: mean {final[:, 0].min():.1f}-{final[:, 0].max():.1f}, "
          f"RMS {final[:, 1].min():.1f}-{final[:, 1].max():.1f}")
    print(f"clipped pixels: max {100 * max(clipped):.2f}% of a face, mean {100 * np.mean(clipped):.2f}%")
    print(f"check images -> {CHECK_DIR}")


if __name__ == "__main__":
    main()

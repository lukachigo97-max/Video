"""Soften lip colour (redness inside the beard) on a frame. Test tool for the lip retouch."""
import sys
import numpy as np
from PIL import Image, ImageFilter

def lip_mask(a):
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    sat = (mx - mn) / (mx + 1e-6)
    val = mx / 255
    # hue in degrees for red-ish pixels (R is max)
    hue = np.where(mx == R, 60 * ((G - B) / (mx - mn + 1e-6)), 99)
    red = np.clip((20 - hue) / 5, 0, 1) * np.clip((R - G - 42) / 12, 0, 1)
    red *= np.clip((sat - 0.36) / 0.08, 0, 1) * np.clip((val - 0.30) / 0.08, 0, 1) * np.clip((0.82 - val) / 0.08, 0, 1)
    # lips sit inside the beard: density of dark pixels around
    dark = Image.fromarray(((val < 0.36) * 255).astype(np.uint8)).resize((a.shape[1] // 4, a.shape[0] // 4))
    beard = np.asarray(dark.filter(ImageFilter.BoxBlur(16)).resize((a.shape[1], a.shape[0]))).astype(np.float32) / 255
    m = red * np.clip((beard - 0.16) / 0.12, 0, 1)
    mi = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(5))
    return np.asarray(mi).astype(np.float32) / 255

def soften(a, strength):
    k = lip_mask(a)[..., None] * strength
    grey = a.mean(-1, keepdims=True)
    target = (grey + (a - grey) * 0.72) * 0.9
    target[..., 0] *= 0.96  # a touch less red, toward the skin tone
    return a * (1 - k) + target * k, k

if __name__ == "__main__":
    a = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float32)
    out, k = soften(a, float(sys.argv[3]))
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(sys.argv[2])
    Image.fromarray((k[..., 0] * 255).astype(np.uint8)).save(sys.argv[2] + ".mask.png")

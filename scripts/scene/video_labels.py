"""Label the frames drawn by `browser.mjs video` with what is known about each part, and encode the film.

usage: python scripts/scene/video_labels.py                 writes build/release/market_street_1906.mp4
       python scripts/scene/video_labels.py 45 160 290      writes those frames to build/renders/video_check.jpg
Colours come from the evidence levels in build/web/evidence.json, so a label cannot claim more than the model does.
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SRC, W, H, END = ROOT / "build/video", 1920, 1080, 300
COLOUR = {"corroborated": (112, 176, 104), "observed": (118, 146, 236), "inferred": (236, 176, 46), "hypothetical": (226, 64, 64)}
KEY = {"corroborated": "Two or more sources", "observed": "One source", "inferred": "Worked out", "hypothetical": "Guess"}
# point, evidence entry, side, row, first and last frame, title, text
LABELS = [
    ("wood", "wood|signs", "left", 0, 8, 92, "S. N. Wood & Co. sign", "Readable in the 1906 film\nand a 1905 photograph"),
    ("pianos", "history|signs", "middle", 0, 30, 112, "Pianos sign", "Readable in the 1906 film,\npartly in a photograph"),
    ("mutual", "mutual|side", "left", 0, 104, 188, "Mutual Savings Bank: side wall", "Windows placed from three frames\nof the 1906 film"),
    ("kamm", "s-715|front", "right", 0, 124, 206, "Kamm Building: front", "From a photograph of 18 April\n1906, scaled by the film"),
    ("blinds", "s-715|blinds", "right", 1, 150, 226, "Window blinds", "Real for the period, but their\npositions are random"),
    ("dome", "call|dome", "left", 0, 200, 999, "Call Building: dome", "Shape measured from photographs"),
    ("ferguson", "s-719|boards", "right", 0, 218, 999, "Ferguson's saloon: sign", "Listed here in 1905. The sign\nitself was never seen"),
    ("call", "call|shaft", "left", 1, 226, 999, "Call Building: main floors", "Measured in two photographs\nand visible in the film"),
]


def ease(t: float) -> float:
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def fonts() -> list:
    f = font_manager.findfont(font_manager.FontProperties(family=["Georgia", "DejaVu Serif"]))
    return [ImageFont.truetype(f, s) for s in (46, 36, 30)]


def layer(f: int, points: dict, levels: dict, big, mid, small) -> np.ndarray:
    im, dark, pale = Image.new("RGBA", (W, H)), (18, 16, 13, 210), (240, 233, 218, 255)
    for point, entry, side, row, a, b, title, text in LABELS:
        alpha = min(ease((f - a) / 9), ease((b - f) / 9))
        if alpha <= 0:
            continue
        one = Image.new("RGBA", (W, H))
        d, colour, lines = ImageDraw.Draw(one), COLOUR[levels[entry]["level"]], text.split("\n")
        w = max(d.textlength(title, big) + 50, *(d.textlength(t, mid) for t in lines)) + 56
        x, y, h = {"left": 54, "middle": 1010, "right": W - 54 - w}[side], 54 + row * 208, 98 + 45 * len(lines)
        sx, sy, (px, py) = x if side == "right" else x + w, y + h / 2, points[str(f)][point]
        far = np.hypot(px - sx, py - sy)
        ex, ey = px - (px - sx) / far * 9, py - (py - sy) / far * 9
        for c, wide in ((dark, 8), ((*colour, 255), 4)):
            d.line((sx, sy, ex, ey), fill=c, width=wide)
        d.ellipse((px - 12, py - 12, px + 12, py + 12), outline=dark, width=3)
        d.ellipse((px - 9, py - 9, px + 9, py + 9), outline=(*colour, 255), width=5)
        d.rounded_rectangle((x, y, x + w, y + h), 10, fill=(20, 18, 15, 214))
        bar = x if side == "left" else x + w - 7
        d.rectangle((bar, y + 12, bar + 7, y + h - 12), fill=(*colour, 255))
        d.ellipse((x + 28, y + 33, x + 56, y + 61), fill=(*colour, 255))
        d.text((x + 72, y + 47), title, font=big, fill=(246, 241, 230, 255), anchor="lm")
        for i, t in enumerate(lines):
            d.text((x + 28, y + 84 + 45 * i), t, font=mid, fill=(226, 218, 200, 255))
        q = np.asarray(one).copy()
        q[..., 3] = (q[..., 3] * alpha).astype(np.uint8)
        im.alpha_composite(Image.fromarray(q))
    d, last = ImageDraw.Draw(im), "People and traffic are invented"
    w = sum(d.textlength(t, small) + 68 for t in KEY.values()) + d.textlength(last, small) + 34
    x, y = (W - w) / 2, H - 84
    d.rounded_rectangle((x - 28, y, x + w + 20, y + 52), 10, fill=(20, 18, 15, 200))
    for level, t in KEY.items():
        d.ellipse((x, y + 16, x + 20, y + 36), fill=(*COLOUR[level], 255))
        d.text((x + 30, y + 26), t, font=small, fill=pale, anchor="lm")
        x += d.textlength(t, small) + 68
    d.line((x - 12, y + 12, x - 12, y + 40), fill=(150, 140, 120, 255), width=2)
    d.text((x + 12, y + 26), last, font=small, fill=pale, anchor="lm")
    return np.asarray(im).astype(np.float32)


def main() -> int:
    levels = json.loads((ROOT / "build/web/evidence.json").read_text())
    points = {k: v for p in SRC.glob("points_*.json") for k, v in json.loads(p.read_text()).items()}
    kit = fonts()

    def frame(f: int) -> np.ndarray:
        im, top = cv2.imread(str(SRC / f"{f:04}.jpg")).astype(np.float32), layer(f, points, levels, *kit)
        k = top[..., 3:] / 255
        return np.clip(im * (1 - k) + top[..., 2::-1] * k + .5, 0, 255).astype(np.uint8)

    if sys.argv[1:]:
        cv2.imwrite(str(ROOT / "build/renders/video_check.jpg"), np.vstack([cv2.resize(frame(int(f)), (960, 540), interpolation=cv2.INTER_AREA) for f in sys.argv[1:]]))
        return 0
    out = ROOT / "build/release/market_street_1906.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    bt = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    enc = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-profile:v", "high", *bt,
                            "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for f in range(END):
        enc.stdin.write(frame(f).tobytes())
    enc.stdin.close()
    print(out, f"{out.stat().st_size / 1e6:.0f} MB") if (code := enc.wait()) == 0 else None
    return code


if __name__ == "__main__":
    sys.exit(main())

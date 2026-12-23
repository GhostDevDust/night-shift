"""The painting on the front of the quest board: a heroic janitor mopping, "CLEANLINESS IS GODLINESS".

  python Tools/sd_painting.py paint [seed ...]     Stable Diffusion (ComfyUI on 127.0.0.1:8188) -> Art/painting/raw_<seed>.png
  python Tools/sd_painting.py frame <seed>         lettering + canvas on a raw painting -> Art/textures/T_PaintingJanitor.png
  python Tools/sd_painting.py cork                 the cork on the back of the board -> Art/textures/T_Cork.png

Then `Tools/assets.ps1 textures` imports it (MI_PaintingJanitor). SD can't letter, so the banner is drawn here.
The board uses seed 404 (Art/painting/raw_404.png): `python Tools/sd_painting.py frame 404` rebuilds it.
"""
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "Art" / "painting"
TEX = ROOT / "Art" / "textures"
API = "http://127.0.0.1:8188"
W, H = 768, 576

PROMPT = ("oil painting on canvas, heroic portrait of a proud muscular janitor seen from a low angle, standing tall like "
          "a conquering hero, gripping a long wooden mop upright like a banner, blue work overalls and cap, chin raised, "
          "gazing toward the light, golden sunbeams and clouds behind him, a gleaming mopped floor at his feet, a bucket, "
          "soviet propaganda painting, socialist realism, romanticism, thick impasto brushstrokes, painterly, "
          "visible canvas texture, warm golden palette, museum masterpiece")
NEG = ("photo, photograph, photorealistic, realistic photo, text, words, letters, writing, watermark, signature, frame, border, photo, 3d render, cgi, blurry, lowres, "
       "deformed, extra limbs, extra fingers, bad hands, two heads, cropped head, ugly, nsfw")


def post(path, data):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


def txt2img(seed):
    wf = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "DreamShaper_8_pruned.safetensors"}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": PROMPT, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": W, "height": H, "batch_size": 1}},
        "6": {"class_type": "VAELoader", "inputs": {"vae_name": "vae-ft-mse-840000-ema-pruned.safetensors"}},
        "7": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0],
              "latent_image": ["4", 0], "seed": seed, "steps": 28, "cfg": 7.0, "sampler_name": "dpmpp_2m",
              "scheduler": "karras", "denoise": 1.0}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["6", 0]}},
        "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "ns_painting"}},
    }
    pid = post("/prompt", {"prompt": wf})["prompt_id"]
    while True:
        time.sleep(3)
        hist = json.loads(urllib.request.urlopen(f"{API}/history/{pid}").read())
        if pid in hist:
            st = hist[pid].get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError(json.dumps(st)[:800])
            o = hist[pid]["outputs"]["9"]["images"][0]
            url = f"{API}/view?filename={o['filename']}&subfolder={o['subfolder']}&type=output"
            out = RAW / f"raw_{seed}.png"
            out.write_bytes(urllib.request.urlopen(url).read())
            return out


def font(names, size):
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default()


def frame(seed):
    """Upscale, add a painted ribbon with the motto, canvas weave and a soft varnish vignette."""
    im = Image.open(RAW / f"raw_{seed}.png").convert("RGB").resize((1024, 768), Image.LANCZOS)
    w, h = im.size
    d = ImageDraw.Draw(im, "RGBA")
    # the ribbon: a cream banner with folded tails, low across the painting
    cy, bh = int(h * 0.865), 74
    x0, x1 = int(w * 0.12), int(w * 0.88)
    tail = 70
    shade = (150, 104, 52, 255)
    cream = (243, 226, 178, 255)
    ink = (58, 34, 22, 255)
    for side in (-1, 1):
        xe = x0 if side < 0 else x1
        pts = [(xe, cy - bh // 2 + 14), (xe + side * tail, cy - bh // 2 + 14), (xe + side * (tail - 26), cy + 10),
               (xe + side * tail, cy + bh // 2 + 14), (xe, cy + bh // 2 + 14)]
        d.polygon(pts, fill=shade, outline=ink)
    top = [(x0 + i * (x1 - x0) / 40, cy - bh / 2 - 10 * math.sin(math.pi * i / 40)) for i in range(41)]
    bot = [(x0 + i * (x1 - x0) / 40, cy + bh / 2 - 10 * math.sin(math.pi * i / 40)) for i in range(40, -1, -1)]
    d.polygon(top + bot, fill=cream, outline=ink)
    d.line(top, fill=ink, width=3)
    d.line(bot, fill=ink, width=3)
    # the motto, letter by letter along the ribbon's arc
    txt = "CLEANLINESS IS GODLINESS"
    f = font(["georgiab.ttf", "timesbd.ttf", "cambriab.ttf", "arialbd.ttf"], 44)
    widths = [d.textlength(c, font=f) for c in txt]
    total = sum(widths) + 2.5 * (len(txt) - 1)
    x = (w - total) / 2
    for c, cw in zip(txt, widths):
        u = (x + cw / 2 - x0) / (x1 - x0)
        y = cy - 10 * math.sin(math.pi * u)
        ang = -math.degrees(math.atan(-10 * math.pi / (x1 - x0) * math.cos(math.pi * u)))
        g = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((40, 40), c, font=f, fill=ink, anchor="mm")
        g = g.rotate(ang, resample=Image.BICUBIC)
        im.paste(g, (int(x + cw / 2 - 40), int(y - 40)), g)
        x += cw + 2.5
    # canvas weave + varnish: a fine crosshatch and a warm darkening toward the edges
    a = np.asarray(im).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:h, 0:w]
    weave = 0.035 * (np.sin(xx * 1.9) * np.sin(yy * 1.9))
    rng = np.random.default_rng(seed)
    grain = rng.normal(0, 0.018, (h, w))
    vig = ((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2
    dark = 1.0 - 0.28 * np.clip(vig - 0.25, 0, 1.4)
    a = a * dark[..., None] + (weave + grain)[..., None]
    a = a * np.array([1.03, 0.99, 0.9])           # old varnish yellows it a touch
    out = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.SMOOTH)
    TEX.mkdir(parents=True, exist_ok=True)
    out.save(TEX / "T_PaintingJanitor.png")
    print("wrote", TEX / "T_PaintingJanitor.png")


def cork():
    """Pressed cork: warm tan granules at a few scales, a few dark specks and old pin holes."""
    n = 1024
    rng = np.random.default_rng(7)
    a = np.zeros((n, n))
    for cell, amp in ((3, 0.5), (7, 0.3), (19, 0.2)):
        g = rng.random((n // cell + 2, n // cell + 2))
        a += amp * np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)) / 255.0
    a = (a - a.min()) / (a.max() - a.min())
    base = np.array([196, 142, 88]) / 255.0
    rgb = base[None, None, :] * (0.72 + 0.5 * a[..., None])
    specks = rng.random((n, n)) > 0.9965
    rgb[specks] *= 0.45
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for _ in range(40):                       # old pin holes
        x, y = rng.integers(20, n - 20, 2)
        d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(70, 46, 28))
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    im.save(TEX / "T_Cork.png")
    print("wrote", TEX / "T_Cork.png")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "paint"
    if cmd == "paint":
        for s in [int(a) for a in sys.argv[2:]] or [404]:
            print("painted", txt2img(s), flush=True)
    elif cmd == "frame":
        frame(int(sys.argv[2]))
    elif cmd == "cork":
        cork()

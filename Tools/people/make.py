"""Build the blueprint people.

    python Tools/people/make.py                 the whole cast and their true forms -> Art/rig/*.nsm + model sheets
    python Tools/people/make.py Plimpton Gus    just these
    python Tools/people/make.py --quality 0.6   quicker, coarser (for trying a blueprint out)
    python Tools/people/make.py --no-sheets     skip the model sheets

Model sheets go to Art/people/sheets/<Name>.png (standing views, the walk, the true form) and the whole cast to
Art/people/sheets/catalogue.png.
"""
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHEETS = os.path.join(ROOT, "Art", "people", "sheets")


def _views(P, size, clip=None, frames=((0, 0),)):
    import render
    H = P.height
    span = max(H * 1.16, P.mesh.v[:, 2].max() + 8)
    return [render.render(P.render_meshes(clip, f), yaw=y, pitch=5, size=size, center=(0, 0, span * 0.47), span=span) for f, y in frames]


def build_one(args):
    name, quality, sheets = args
    import blueprint, assemble, nsm, render
    bp = blueprint.load("cast/" + name)
    out = {}
    t0 = time.time()
    lines = []
    P = assemble.Person(bp, quality=quality, log=lines.append)
    _, tris, scale = nsm.write(P)
    info = dict(name=name, tris=tris, verts=len(P.mesh.v), height=P.height, scale=scale, alien=None)
    A = None
    if bp.get("alien"):
        A = assemble.Person(bp, alien=True, quality=quality, log=lines.append)
        nsm.write(A)
        info["alien"] = bp["alien"].get("species")
    if sheets:
        os.makedirs(os.path.join(SHEETS, "parts"), exist_ok=True)
        size = (360, 540)
        stand = _views(P, size, None, ((0, 0), (0, 35), (0, 90), (0, 180)))
        idle = _views(P, size, "idle", ((0, 20),))
        walk_side = _views(P, size, "walk", [(f, 90) for f in (0, 2, 4, 6, 8, 10, 12, 14)])
        walk_front = _views(P, size, "walk", [(f, 25) for f in (0, 2, 4, 6, 8, 10, 12, 14)])
        top = np.concatenate(stand + idle + (_views(A, size, "idle", ((0, 0), (0, 35), (0, 90))) if A else [np.ones((size[1], size[0] * 3, 3)) * 0.92]), 1)
        img = np.concatenate([top, np.concatenate(walk_side, 1), np.concatenate(walk_front, 1)], 0)
        render.to_image(img).save(os.path.join(SHEETS, name + ".png"))
        # pieces for the catalogue: front 3/4 of the person and of the true form, and a mid-stride frame
        cat = _views(P, (300, 450), "idle", ((0, 25),)) + _views(P, (300, 450), "walk", ((4, 70),))
        cat += _views(A, (300, 450), "idle", ((0, 25),)) if A else [np.ones((450, 300, 3)) * 0.92]
        render.to_image(np.concatenate(cat, 1)).save(os.path.join(SHEETS, "parts", name + ".png"))
    info["secs"] = time.time() - t0
    info["log"] = lines
    return info


def main():
    import blueprint
    args = sys.argv[1:]
    quality = 1.0
    sheets = True
    names = []
    i = 0
    while i < len(args):
        if args[i] == "--quality":
            quality = float(args[i + 1]); i += 2
        elif args[i] == "--no-sheets":
            sheets = False; i += 1
        else:
            names.append(args[i]); i += 1
    names = names or blueprint.cast()
    t0 = time.time()
    jobs = [(n, quality, sheets) for n in names]
    procs = max(1, min(len(jobs), (os.cpu_count() or 4) // 2))
    with Pool(procs) as pool:
        infos = pool.map(build_one, jobs)
    for inf in infos:
        for ln in inf["log"]:
            print(ln)
        print("%-10s %6d tris  %5d verts  %.0f cm native -> x%.2f  true form: %s  (%.0f s)" % (
            inf["name"], inf["tris"], inf["verts"], inf["height"], inf["scale"], inf["alien"] or "-", inf["secs"]))
    if sheets:
        # the catalogue always shows the whole cast (from the tiles each build leaves behind)
        from PIL import Image, ImageDraw
        names = [n for n in blueprint.cast() if os.path.exists(os.path.join(SHEETS, "parts", n + ".png"))]
        tiles = [Image.open(os.path.join(SHEETS, "parts", n + ".png")) for n in names]
        w, h = tiles[0].size
        cols = 2
        rows = (len(tiles) + cols - 1) // cols
        cat = Image.new("RGB", (w * cols, (h + 34) * rows), (236, 234, 228))
        d = ImageDraw.Draw(cat)
        for k, (n, t) in enumerate(zip(names, tiles)):
            x, y = (k % cols) * w, (k // cols) * (h + 34)
            cat.paste(t, (x, y + 34))
            bp = blueprint.load("cast/" + n)
            d.text((x + 14, y + 10), "%s    extends %s    true form: %s" % (n, blueprint._read("cast/" + n).get("extends", "base/person"),
                                                                           (bp.get("alien") or {}).get("species", "none (human)")), fill=(40, 40, 46))
        cat.save(os.path.join(SHEETS, "catalogue.png"))
    print("done in %.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main()

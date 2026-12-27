"""Builds the refinery / flavour lab meshes (factory_meshes.py) into Art/meshes/*.glb like gen_meshes.py does, and
renders a quick look at each into Saved/factory-previews/<name>.png (the offline renderer the people sheets use), so
a machine can be checked before it goes into Unreal.

  python Tools/preview_factory.py                 all of them
  python Tools/preview_factory.py SM_Flaker ...   just those
  python Tools/preview_factory.py --no-glb ...    previews only
"""
import os
import sys
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "people"))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "Art", "meshes")
PREV = os.path.join(ROOT, "Saved", "factory-previews")


def _one(args):
    name, glb = args
    from factory_meshes import FACTORY_BUILDERS
    import render
    m = FACTORY_BUILDERS[name]()
    tris = len(m.f)
    if glb:
        tris = m.write_glb(os.path.join(OUT, name + ".glb"))
    lo, hi = m.v.min(0), m.v.max(0)
    cen = (lo + hi) / 2
    span = float(max(hi[2] - lo[2], (hi[0] - lo[0]) * 0.8, (hi[1] - lo[1]) * 0.8)) * 1.25 + 4
    mesh = dict(v=m.v, n=m.n, c=m.c, ao=m.ao, mat=m.mat, f=m.f)
    img = render.render([mesh], yaw=-28.0, pitch=14.0, size=(560, 560), center=tuple(cen), span=span, ss=1,
                        floor=True, floor_z=float(lo[2]))
    render.to_image(img).save(os.path.join(PREV, name + ".png"))
    return "%s %d tris" % (name, tris)


if __name__ == "__main__":
    from factory_meshes import FACTORY_BUILDERS
    os.makedirs(PREV, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    glb = "--no-glb" not in sys.argv
    names = args or list(FACTORY_BUILDERS)
    with Pool(min(8, len(names))) as pool:
        for line in pool.imap_unordered(_one, [(n, glb) for n in names]):
            print(line, flush=True)

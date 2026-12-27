import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib, ns_assets
importlib.reload(ns_assets)
which = os.environ.get("NS_ASSETS", "all")
if which in ("all", "materials"):
    ns_assets.materials()
if which in ("all", "materials", "people"):
    ns_assets.people_materials()
if which in ("all", "outline"):
    import ns_outline
    ns_outline.outline_material()
if which in ("all", "sounds"):
    import ns_sounds
    ns_sounds.import_sounds()
if which in ("all", "grime"):
    ns_assets.add_grime()
if which in ("all", "decals"):
    ns_assets.decal_master()
if which in ("all", "plastic"):
    ns_assets.plastic_master()
if which in ("all", "textures"):
    ns_assets.import_textures()
if which in ("all", "meshes"):
    names = os.environ.get("NS_MESHES")
    ns_assets.import_meshes(names.split(",") if names else None)
if which == "collision":
    ns_assets.ensure_collision()

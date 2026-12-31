"""Materials and mesh import for Night Shift. Run inside the editor (UnrealEditor-Cmd -run=pythonscript).

  ns_assets.materials()          builds the master materials and instances
  ns_assets.import_meshes(names) imports Art/meshes/<name>.glb into /Game/NightShift/Meshes and sets their slots
  ns_assets.ensure_collision()   gives every imported mesh simple collision (a box) if it has none
"""
import os
import unreal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESH_SRC = os.path.join(ROOT, "Art", "meshes")
MAT_DIR = "/Game/NightShift/Materials"
MESH_DIR = "/Game/NightShift/Meshes"

eas = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


def _fresh(name, folder, cls, factory):
    path = folder + "/" + name
    if eas.does_asset_exist(path):
        eas.delete_asset(path)
    a = tools.create_asset(name, folder, cls, factory)
    if isinstance(a, unreal.Material):
        a.set_editor_property("used_with_instanced_static_meshes", True)   # cans, rails, troughs, suds are ISMs
    return a


def _param(m, cls, name, default, x, y):
    e = mel.create_material_expression(m, cls, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", default)
    return e


def _vc_master():
    """Vertex-colour master: base = VC.rgb darkened by the baked AO in VC.a, AO = VC.a, a soft rim (fresnel) and
    an optional glow. Every SDF mesh uses one of its three instances."""
    m = _fresh("M_VC", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    E = lambda cls, x, y: mel.create_material_expression(m, cls, x, y)
    C = mel.connect_material_expressions
    vc = E(unreal.MaterialExpressionVertexColor, -1200, 0)
    ao_floor = _param(m, unreal.MaterialExpressionScalarParameter, "AOFloor", 0.45, -1200, 300)
    one = E(unreal.MaterialExpressionConstant, -1200, 400); one.set_editor_property("r", 1.0)
    lerp_ao = E(unreal.MaterialExpressionLinearInterpolate, -950, 250)
    C(ao_floor, "", lerp_ao, "A"); C(one, "", lerp_ao, "B"); C(vc, "A", lerp_ao, "Alpha")
    tint = _param(m, unreal.MaterialExpressionVectorParameter, "Tint", unreal.LinearColor(1, 1, 1, 1), -1200, -250)
    base0 = E(unreal.MaterialExpressionMultiply, -950, -100)
    C(vc, "", base0, "A"); C(tint, "", base0, "B")
    # hazard stripes (the "hazard" slot): drawn per pixel from the object-space position, so they stay crisp on
    # coarse meshes and ride along with moving parts. Vertex colour gives the light stripe colour.
    hzk = _param(m, unreal.MaterialExpressionScalarParameter, "Hazard", 0.0, -1200, -450)
    per = _param(m, unreal.MaterialExpressionScalarParameter, "StripeCm", 22.0, -1200, -550)
    ink = _param(m, unreal.MaterialExpressionVectorParameter, "Ink", unreal.LinearColor(0.018, 0.018, 0.024, 1), -1200, -650)
    lp = E(unreal.MaterialExpressionLocalPosition, -1200, -750)
    cu = E(unreal.MaterialExpressionCustom, -950, -500)
    cu.set_editor_property("code",
        """// diagonal stripes wrapped around the object's Z axis (arc length), so cylinders and boxes both read evenly
float s = (atan2(P.y, P.x) * length(P.xy) + P.z) / Per;
float w = clamp(fwidth(s) * 1.5, 1e-4, 0.5);
float tri = abs(frac(s) - 0.5) * 2;
return K * smoothstep(0.5 - w, 0.5 + w, tri);""")
    cu.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    ins = []
    for nm in ("P", "Per", "K"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cu.set_editor_property("inputs", ins)
    C(lp, "", cu, "P"); C(per, "", cu, "Per"); C(hzk, "", cu, "K")
    hz0 = E(unreal.MaterialExpressionLinearInterpolate, -800, -200)
    C(base0, "", hz0, "A"); C(ink, "", hz0, "B"); C(cu, "", hz0, "Alpha")
    # patches (cow spots): UV0.x is a smooth field, UV0.y masks where it applies; thresholded per pixel
    uv = E(unreal.MaterialExpressionTextureCoordinate, -1200, -850)
    sthr = _param(m, unreal.MaterialExpressionScalarParameter, "SpotThreshold", 0.6, -1200, -950)
    scol = _param(m, unreal.MaterialExpressionVectorParameter, "SpotColor", unreal.LinearColor(0.022, 0.018, 0.018, 1), -1200, -1050)
    sp = E(unreal.MaterialExpressionCustom, -950, -850)
    sp.set_editor_property("code", """float w = clamp(fwidth(UV.x) * 1.2, 0.002, 0.05);
return UV.y * smoothstep(T - w, T + w, UV.x);""")
    sp.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    ins2 = []
    for nm in ("UV", "T"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins2.append(ci)
    sp.set_editor_property("inputs", ins2)
    C(uv, "", sp, "UV"); C(sthr, "", sp, "T")
    hz = E(unreal.MaterialExpressionLinearInterpolate, -700, -300)
    C(hz0, "", hz, "A"); C(scol, "", hz, "B"); C(sp, "", hz, "Alpha")
    base = E(unreal.MaterialExpressionMultiply, -700, 0)
    C(hz, "", base, "A"); C(lerp_ao, "", base, "B")
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(vc, "A", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
    rough = _param(m, unreal.MaterialExpressionScalarParameter, "Roughness", 0.7, -400, 200)
    spec = _param(m, unreal.MaterialExpressionScalarParameter, "Specular", 0.35, -400, 300)
    metal = _param(m, unreal.MaterialExpressionScalarParameter, "Metallic", 0.0, -400, 400)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    # emissive = colour * (Glow + Rim * fresnel)
    fres = E(unreal.MaterialExpressionFresnel, -950, 600)
    fres.set_editor_property("exponent", 3.0)
    rim = _param(m, unreal.MaterialExpressionScalarParameter, "Rim", 0.12, -950, 750)
    rimm = E(unreal.MaterialExpressionMultiply, -750, 650); C(fres, "", rimm, "A"); C(rim, "", rimm, "B")
    glow = _param(m, unreal.MaterialExpressionScalarParameter, "Glow", 0.0, -750, 800)
    gsum = E(unreal.MaterialExpressionAdd, -550, 700); C(rimm, "", gsum, "A"); C(glow, "", gsum, "B")
    em = E(unreal.MaterialExpressionMultiply, -350, 600); C(hz, "", em, "A"); C(gsum, "", em, "B")
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eas.save_loaded_asset(m)
    return m


def _instance(name, parent, scalars=None, vectors=None):
    mi = _fresh(name, MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    for k, v in (scalars or {}).items():
        mel.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in (vectors or {}).items():
        mel.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1) if len(v) == 3 else unreal.LinearColor(*v))
    eas.save_loaded_asset(mi)
    return mi


def _flat_master():
    """Plain colour for walls and the room shell (engine cubes): Color, Roughness, and optional world-space grid
    lines (GridCm > 0) for tiles, with a darker Grout colour."""
    m = _fresh("M_Flat", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    E = lambda cls, x, y: mel.create_material_expression(m, cls, x, y)
    C = mel.connect_material_expressions
    col = _param(m, unreal.MaterialExpressionVectorParameter, "Color", unreal.LinearColor(0.8, 0.8, 0.8, 1), -900, -200)
    grout = _param(m, unreal.MaterialExpressionVectorParameter, "Grout", unreal.LinearColor(0.5, 0.5, 0.5, 1), -900, -50)
    grid = _param(m, unreal.MaterialExpressionScalarParameter, "GridCm", 0.0, -900, 100)
    line = _param(m, unreal.MaterialExpressionScalarParameter, "LineCm", 1.2, -900, 200)
    wp = E(unreal.MaterialExpressionWorldPosition, -900, 300)
    nrm = E(unreal.MaterialExpressionVertexNormalWS, -900, 400)
    cu = E(unreal.MaterialExpressionCustom, -600, 150)
    cu.set_editor_property("code",
        "if (Grid <= 0) return 0;\n"
        "float3 a = abs(N);\n"
        "float2 uv = a.z > 0.6 ? P.xy : (a.x > a.y ? P.yz : P.xz);\n"
        "float2 g = abs(frac(uv / Grid + 0.5) - 0.5) * Grid;\n"
        "float d = min(g.x, g.y);\n"
        "return 1 - smoothstep(Line * 0.5, Line, d);")
    cu.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    ins = []
    for nm in ("Grid", "Line", "P", "N"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cu.set_editor_property("inputs", ins)
    C(grid, "", cu, "Grid"); C(line, "", cu, "Line"); C(wp, "", cu, "P"); C(nrm, "", cu, "N")
    lerp = E(unreal.MaterialExpressionLinearInterpolate, -300, 0)
    C(col, "", lerp, "A"); C(grout, "", lerp, "B"); C(cu, "", lerp, "Alpha")
    mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = _param(m, unreal.MaterialExpressionScalarParameter, "Roughness", 0.8, -300, 250)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    glow = _param(m, unreal.MaterialExpressionScalarParameter, "Glow", 0.0, -500, 450)
    em = E(unreal.MaterialExpressionMultiply, -300, 400); C(col, "", em, "A"); C(glow, "", em, "B")
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eas.save_loaded_asset(m)
    return m


def _image_master():
    """Unlit-ish texture for posters and screens: Tex * Glow emissive plus a lit base."""
    m = _fresh("M_Image", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    E = lambda cls, x, y: mel.create_material_expression(m, cls, x, y)
    C = mel.connect_material_expressions
    tex = E(unreal.MaterialExpressionTextureSampleParameter2D, -600, 0)
    tex.set_editor_property("parameter_name", "Tex")
    tex.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/DefaultTexture"))
    mel.connect_material_property(tex, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    glow = _param(m, unreal.MaterialExpressionScalarParameter, "Glow", 0.0, -600, 300)
    em = E(unreal.MaterialExpressionMultiply, -300, 250); C(tex, "RGB", em, "A"); C(glow, "", em, "B")
    mel.connect_material_property(em, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    rough = _param(m, unreal.MaterialExpressionScalarParameter, "Roughness", 0.6, -300, 400)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    eas.save_loaded_asset(m)
    return m


VC = {}


def materials():
    vc = _vc_master()
    VC["matte"] = _instance("MI_VC_Matte", vc, {"Roughness": 0.75, "Specular": 0.3})
    VC["gloss"] = _instance("MI_VC_Gloss", vc, {"Roughness": 0.38, "Specular": 0.5, "Rim": 0.08})
    VC["glow"] = _instance("MI_VC_Glow", vc, {"Glow": 3.0, "Rim": 0.0, "AOFloor": 1.0})
    VC["hazard"] = _instance("MI_VC_Hazard", vc, {"Roughness": 0.55, "Specular": 0.4, "Hazard": 1.0})
    _flat_master()
    _image_master()
    unreal.log_warning("materials built")


def import_meshes(names=None):
    for k in ("matte", "gloss", "glow", "hazard"):
        VC[k] = eas.load_asset(MAT_DIR + "/MI_VC_" + k.capitalize())
    files = sorted(f for f in os.listdir(MESH_SRC) if f.endswith(".glb"))
    if names:
        files = [f for f in files if f[:-4] in names]
    tasks = []
    for f in files:
        name = f[:-4]
        if eas.does_directory_exist(MESH_DIR + "/" + name):
            eas.delete_directory(MESH_DIR + "/" + name)
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(MESH_SRC, f))
        t.set_editor_property("destination_path", MESH_DIR + "/" + name)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", False)
        tasks.append((name, t))
    tools.import_asset_tasks([t for _, t in tasks])
    for name, t in tasks:
        folder = MESH_DIR + "/" + name
        sm = None
        for p in eas.list_assets(folder, recursive=True):
            a = eas.load_asset(p)
            if isinstance(a, unreal.StaticMesh):
                sm = a
        if sm is None:
            unreal.log_error("import failed: " + name)
            continue
        mats = sm.get_editor_property("static_materials")
        for i, sl in enumerate(mats):
            slot = str(sl.get_editor_property("material_slot_name")).lower()
            key = ("glow" if "glow" in slot else "gloss" if "gloss" in slot else "hazard" if "hazard" in slot
                   else "matte")
            sm.set_material(i, VC[key])
        # drop everything the importer made except the mesh, then move the mesh to MESH_DIR/<name>
        for p in eas.list_assets(folder, recursive=True):
            if eas.load_asset(p) != sm:
                eas.delete_asset(p)
        dest = MESH_DIR + "/" + name + "/" + name
        if sm.get_path_name().split(".")[0] != dest:
            eas.rename_asset(sm.get_path_name().split(".")[0], dest)
        sm = eas.load_asset(dest)
        # Interchange turns Nanite on; the GTX 970 can't run it (and the fallback mesh is a ~5% proxy)
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        if hasattr(sms, "set_nanite_settings"):
            sms.set_nanite_settings(sm, ns, True)
        else:
            sm.set_editor_property("nanite_settings", ns)
        b = sm.get_bounding_box()
        unreal.log_warning("mesh %s tris=%d min=%s max=%s" % (name, sm.get_num_triangles(0), b.min, b.max))
        eas.save_loaded_asset(sm)
    # and every mesh already in there too: props placed with collision have to block the janitor and the navmesh
    ensure_collision()


def _simple_count(geom):
    return sum(len(geom.get_editor_property(k) or []) for k in ("box_elems", "convex_elems", "sphyl_elems", "sphere_elems"))


EXACT_COLLISION = {"SM_Toilet", "SM_Sink",
                   # the street (night three): a lamp's or a film light's hull would be a wedge of air you can't walk or see through,
                   # and you step into the phone booth and stand behind the kiosk's counter
                   "SM_StreetLamp", "SM_TrafficLight", "SM_FilmLight", "SM_TVCamera", "SM_PhoneBooth", "SM_Kiosk", "SM_Bench",
                   "SM_ParkingMeter", "SM_Ladder", "SM_Meteor", "SM_NewsVan",
                   # the plant's other floors (Dec 30): the camera sits down inside the reject bin (a hull would cover it),
                   # you see between the tripod's legs and the uplink mast's lattice, the backdrop's sheet is thin
                   "SM_RejectBin", "SM_BadgeCam", "SM_UplinkMast", "SM_Backdrop", "SM_DummyRack"}


def ensure_collision(names=None):
    """Simple collision for the generated meshes. Sweeps (the janitor's capsule, the people's) and the navmesh only
    see simple collision, so a mesh without any can't block anything. The importer usually makes a convex hull; a
    mesh that has none gets a box round its bounds. Runs on everything under MESH_DIR (or just these names)."""
    kept, boxed, failed = 0, [], []
    for p in eas.list_assets(MESH_DIR, recursive=True, include_folder=False):
        sm = eas.load_asset(p)
        if not isinstance(sm, unreal.StaticMesh) or (names and sm.get_name() not in names):
            continue
        bs = sm.get_editor_property("body_setup")
        # things you reach round or look past up close collide with their own shape: a toilet's hull spans the bowl
        # to the tank lid and hid the camera tucked behind it from the janitor's reach
        if sm.get_name() in EXACT_COLLISION and bs is not None:
            if bs.get_editor_property("collision_trace_flag") != unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE:
                bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                sm.modify()
                eas.save_loaded_asset(sm, False)
                boxed.append(sm.get_name() + " (own shape)")
            else:
                kept += 1
            continue
        geom = bs.get_editor_property("agg_geom") if bs else None
        if geom is not None and _simple_count(geom) > 0:
            kept += 1
            continue
        try:
            b = sm.get_bounding_box()
            e = unreal.KBoxElem()
            e.set_editor_property("center", (b.min + b.max) * 0.5)
            e.set_editor_property("x", max(1.0, b.max.x - b.min.x))
            e.set_editor_property("y", max(1.0, b.max.y - b.min.y))
            e.set_editor_property("z", max(1.0, b.max.z - b.min.z))
            if bs is None:
                bs = unreal.BodySetup(outer=sm)
                sm.set_editor_property("body_setup", bs)
            geom = bs.get_editor_property("agg_geom")
            geom.set_editor_property("box_elems", [e])
            bs.set_editor_property("agg_geom", geom)
            if _simple_count(bs.get_editor_property("agg_geom")) == 0:
                raise RuntimeError("the box didn't stick")
            sm.modify()
            eas.save_loaded_asset(sm, False)
            boxed.append(sm.get_name())
        except Exception as ex:  # noqa
            failed.append("%s (%s)" % (sm.get_name(), ex))
    unreal.log_warning("mesh collision: %d already had it, boxed %s%s" % (
        kept, boxed or "none", (", FAILED: %s" % failed) if failed else ""))


TEX_SRC = os.path.join(ROOT, "Art", "textures")
TEX_DIR = "/Game/NightShift/Textures"


def import_textures():
    """Art/textures/*.png -> /Game/NightShift/Textures, plus an MI_<name> (M_Image) for each."""
    parent = eas.load_asset(MAT_DIR + "/M_Image")
    tasks = []
    for f in sorted(os.listdir(TEX_SRC)):
        if not f.endswith(".png"):
            continue
        t = unreal.AssetImportTask()
        t.set_editor_property("filename", os.path.join(TEX_SRC, f))
        t.set_editor_property("destination_path", TEX_DIR)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", True)
        tasks.append((f[:-4], t))
    tools.import_asset_tasks([t for _, t in tasks])
    for name, _ in tasks:
        tex = eas.load_asset(TEX_DIR + "/" + name)
        if tex is None:
            unreal.log_error("texture import failed: " + name)
            continue
        if name.startswith("T_Decal"):
            # decals get a deferred-decal instance (M_Decal), not the M_Image card material
            mi = _instance("MI_Decal_" + name[len("T_Decal"):], decal_master())
        else:
            mi = _instance("MI_" + name[2:], parent, {"Glow": 0.0})
        mel.set_material_instance_texture_parameter_value(mi, "Tex", tex)
        eas.save_loaded_asset(mi)
    unreal.log_warning("textures built: %d" % len(tasks))



# ---------------------------------------------------------------------------------------------- decals + grime
def plastic_master():
    """M_Plastic: see-through tinted plastic (the strip curtains in the refinery's and the lab's doorways): Color,
    Opacity, Roughness. Translucent, lit per pixel, no depth (so the ink outline leaves it alone)."""
    m = _fresh("M_Plastic", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    m.set_editor_property("two_sided", True)
    col = _param(m, unreal.MaterialExpressionVectorParameter, "Color", unreal.LinearColor(0.6, 0.75, 0.8, 1), -600, 0)
    op = _param(m, unreal.MaterialExpressionScalarParameter, "Opacity", 0.35, -600, 200)
    rough = _param(m, unreal.MaterialExpressionScalarParameter, "Roughness", 0.2, -600, 350)
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    eas.save_loaded_asset(m)
    unreal.log_warning("plastic built")
    return m


def decal_master():
    """M_Decal (deferred decal, translucent): Tex, Opacity, Tint, Roughness. Created once; edited in place after."""
    path = MAT_DIR + "/M_Decal"
    if eas.does_asset_exist(path):
        return eas.load_asset(path)
    m = tools.create_asset("M_Decal", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    E = lambda cls, x, y: mel.create_material_expression(m, cls, x, y)
    C = mel.connect_material_expressions
    tex = E(unreal.MaterialExpressionTextureSampleParameter2D, -700, 0)
    tex.set_editor_property("parameter_name", "Tex")
    tex.set_editor_property("texture", unreal.load_asset("/Engine/EngineResources/DefaultTexture"))
    tint = _param(m, unreal.MaterialExpressionVectorParameter, "Tint", unreal.LinearColor(1, 1, 1, 1), -700, 250)
    op = _param(m, unreal.MaterialExpressionScalarParameter, "Opacity", 1.0, -700, 400)
    rough = _param(m, unreal.MaterialExpressionScalarParameter, "Roughness", 0.8, -400, 500)
    base = E(unreal.MaterialExpressionMultiply, -400, 0); C(tex, "RGB", base, "A"); C(tint, "", base, "B")
    oa = E(unreal.MaterialExpressionMultiply, -400, 250); C(tex, "A", oa, "A"); C(op, "", oa, "B")
    mel.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(oa, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    eas.save_loaded_asset(m)
    unreal.log_warning("decal master built")
    return m


GRIME_HLSL = """
if (Grime <= 0) return Base;
float3 qq = P / max(Scale, 1.0);
float n = 0, amp = 0.65, tot = 0;
for (int o = 0; o < 2; o++)
{
    float3 ii = floor(qq), ff = frac(qq);
    ff = ff * ff * (3 - 2 * ff);
    float v = 0;
    for (int c = 0; c < 8; c++)
    {
        float3 off = float3(c & 1, (c >> 1) & 1, (c >> 2) & 1);
        float h = frac(sin(dot(ii + off, float3(127.1, 311.7, 74.7))) * 43758.5453);
        float3 w3 = lerp(1 - ff, ff, off);
        v += h * w3.x * w3.y * w3.z;
    }
    n += v * amp; tot += amp; qq *= 2.7; amp *= 0.4;
}
n /= tot;
float mottle = lerp(0.92, 1.08, n);
float wall = 1 - saturate(abs(N.z) * 1.5);
float low = 1 - 0.25 * wall * (1 - smoothstep(2.0, 60.0, P.z));
float t = (abs(N.x) > abs(N.y) ? P.y : P.x) / 9.0;
float s = frac(sin(floor(t) * 91.7) * 43758.5);
float streak = 1 - 0.06 * wall * smoothstep(0.55, 1.0, s) * (0.6 + 0.4 * n);
return Base * lerp(1.0, mottle * low * streak, Grime);
"""


def add_grime():
    """Edits M_Flat IN PLACE: Grime (0 = off) and GrimeScale (cm) params; mottling, low-wall darkening, faint
    vertical streaks multiplied onto the base colour. Existing MI_Flat_* / NS::Flat() instances keep working."""
    m = eas.load_asset(MAT_DIR + "/M_Flat")
    if "Grime" in [str(n) for n in mel.get_scalar_parameter_names(m)]:
        unreal.log_warning("grime already on M_Flat")
        return
    base_in = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    E = lambda cls, x, y: mel.create_material_expression(m, cls, x, y)
    C = mel.connect_material_expressions
    g = _param(m, unreal.MaterialExpressionScalarParameter, "Grime", 0.0, -300, -500)
    sc = _param(m, unreal.MaterialExpressionScalarParameter, "GrimeScale", 120.0, -300, -400)
    wp = E(unreal.MaterialExpressionWorldPosition, -300, -300)
    nrm = E(unreal.MaterialExpressionVertexNormalWS, -300, -200)
    cu = E(unreal.MaterialExpressionCustom, -100, -300)
    cu.set_editor_property("code", GRIME_HLSL)
    cu.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ins = []
    for nm in ("Base", "P", "N", "Grime", "Scale"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cu.set_editor_property("inputs", ins)
    C(base_in, "", cu, "Base"); C(wp, "", cu, "P"); C(nrm, "", cu, "N"); C(g, "", cu, "Grime"); C(sc, "", cu, "Scale")
    mel.connect_material_property(cu, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.recompile_material(m)
    eas.save_loaded_asset(m)
    unreal.log_warning("grime added to M_Flat")


def people_materials():
    """Skin and cloth looks for the people (instances of the existing M_VC; the master is left alone)."""
    vc = eas.load_asset(MAT_DIR + "/M_VC")
    _instance("MI_VC_Skin", vc, {"Roughness": 0.55, "Specular": 0.32, "Rim": 0.2, "AOFloor": 0.55})
    _instance("MI_VC_Cloth", vc, {"Roughness": 0.93, "Specular": 0.18, "Rim": 0.3, "AOFloor": 0.5})
    unreal.log_warning("people materials built")

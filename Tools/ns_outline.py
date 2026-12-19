"""Post-process ink outline (M_Outline / MI_Outline). Run via assets.ps1 outline."""
import unreal
from ns_assets import _fresh, _param, _instance, MAT_DIR, eas, mel


def outline_material():
    """Post-process ink lines: edges where depth jumps or normals turn, drawn as a darkened, slightly purple line.
    Fades with distance so the far hall doesn't turn to scribble."""
    m = _fresh("M_Outline", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    m.set_editor_property("blendable_location", unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_BLOOM if hasattr(unreal.BlendableLocation, "BL_SCENE_COLOR_BEFORE_BLOOM") else unreal.BlendableLocation.BL_BEFORE_TONEMAPPING)
    E = lambda cls, x, y: mel.create_material_expression(m, cls, x, y)
    C = mel.connect_material_expressions
    st = E(unreal.MaterialExpressionSceneTexture, -900, 0)
    st.set_editor_property("scene_texture_id", unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    dep = E(unreal.MaterialExpressionSceneTexture, -900, 200)       # pulls the depth/normal lookups into the shader
    dep.set_editor_property("scene_texture_id", unreal.SceneTextureId.PPI_SCENE_DEPTH)
    nrm = E(unreal.MaterialExpressionSceneTexture, -900, 300)
    nrm.set_editor_property("scene_texture_id", unreal.SceneTextureId.PPI_WORLD_NORMAL)
    uv = E(unreal.MaterialExpressionTextureCoordinate, -900, 400)
    tex = E(unreal.MaterialExpressionSceneTexelSize, -900, 500)
    width = _param(m, unreal.MaterialExpressionScalarParameter, "Width", 1.2, -900, 600)
    stren = _param(m, unreal.MaterialExpressionScalarParameter, "Strength", 0.75, -900, 700)
    ink = _param(m, unreal.MaterialExpressionVectorParameter, "Ink", unreal.LinearColor(0.10, 0.06, 0.16, 1), -900, 800)
    cu = E(unreal.MaterialExpressionCustom, -450, 300)
    cu.set_editor_property("code", """
float d0 = SceneTextureLookup(UV, 1, false).r;
float3 n0 = SceneTextureLookup(UV, 8, false).rgb;
float e = 0;
float2 o[4] = { float2(1, 0), float2(-1, 0), float2(0, 1), float2(0, -1) };
for (int i = 0; i < 4; i++)
{
    float2 uv2 = UV + o[i] * Texel * Width;
    float d = SceneTextureLookup(uv2, 1, false).r;
    float3 n = SceneTextureLookup(uv2, 8, false).rgb;
    e = max(e, saturate((abs(d - d0) / max(d0, 1.0) - 0.035) * 12.0));
    e = max(e, saturate((0.82 - dot(normalize(n), normalize(n0))) * 4.0));
}
float fade = saturate(1.0 - (d0 - 900.0) / 5000.0);
float k = e * fade * Strength;
float3 c = Scene.rgb;
return lerp(c, c * Ink * 2.2, k);
""")
    cu.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    ins = []
    for nm in ("Scene", "UV", "Texel", "Width", "Strength", "Ink", "Dummy1", "Dummy2"):
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cu.set_editor_property("inputs", ins)
    C(st, "Color", cu, "Scene"); C(uv, "", cu, "UV"); C(tex, "", cu, "Texel"); C(width, "", cu, "Width")
    C(stren, "", cu, "Strength"); C(ink, "", cu, "Ink"); C(dep, "Color", cu, "Dummy1"); C(nrm, "Color", cu, "Dummy2")
    mel.connect_material_property(cu, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    eas.save_loaded_asset(m)
    _instance("MI_Outline", m, {"Width": 1.2, "Strength": 0.75})
    unreal.log_warning("outline built")

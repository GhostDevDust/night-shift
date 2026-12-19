import unreal, json, os
sk = unreal.load_asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin")
pose = unreal.AnimPoseExtensions.get_reference_pose(sk)
names = unreal.AnimPoseExtensions.get_bone_names(pose)
out = []
for n in names:
    t = unreal.AnimPoseExtensions.get_bone_pose(pose, n, unreal.AnimPoseSpaces.WORLD)
    loc = t.translation; q = t.rotation
    try:
        par = str(unreal.AnimPoseExtensions.get_parent_bone_name(pose, n)) if hasattr(unreal.AnimPoseExtensions, "get_parent_bone_name") else ""
    except Exception:
        par = ""
    out.append({"name": str(n), "parent": par, "loc": [loc.x, loc.y, loc.z], "quat": [q.x, q.y, q.z, q.w]})
p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Art", "rig", "manny_ref.json")
json.dump(out, open(p, "w"), indent=1)
unreal.log_warning("skel dumped %d bones; has parent fn %s" % (len(out), hasattr(unreal.AnimPoseExtensions, "get_parent_bone_name")))

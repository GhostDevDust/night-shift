import unreal
A = unreal.AnimPoseExtensions
for path in ("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle", "/Game/Characters/Mannequins/Anims/Unarmed/Walk/MF_Unarmed_Walk_Fwd", "/Game/Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd"):
    a = unreal.load_asset(path)
    d = a.get_play_length()
    ys = []
    opts = unreal.AnimPoseEvaluationOptions()
    for i in range(60):
        t = d * i / 60
        p = A.get_anim_pose_at_time(a, t, opts)
        ys.append(A.get_bone_pose(p, "foot_l", unreal.AnimPoseSpaces.WORLD).translation.y)
        root = A.get_bone_pose(p, "root", unreal.AnimPoseSpaces.WORLD).translation
    unreal.log_warning("ANIM %s dur=%.3f footY %.1f..%.1f root=%s" % (path.split('/')[-1], d, min(ys), max(ys), root))

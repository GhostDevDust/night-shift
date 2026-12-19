#include "NSRig.h"
#include "NSAssets.h"
#include "NightShift.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Async/ParallelFor.h"
#include "HAL/IConsoleManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "BonePose.h"
#include "BoneContainer.h"
#include "Animation/AnimCurveTypes.h"
#include "Animation/AttributesRuntime.h"
#include "Animation/AnimationPoseData.h"
#include "Misc/MemStack.h"

// ============================================================================================ body shapes
namespace NS
{
	const FNSBodyShape& BodyShape(FName Name)
	{
		static TMap<FName, FNSBodyShape> Shapes = [] {
			TMap<FName, FNSBodyShape> M;
			FNSBodyShape Std;                                         // the default cartoon adult
			M.Add(TEXT("std"), Std);
			FNSBodyShape Stout = Std;                                 // short and round (Plimpton, Gus)
			Stout.Leg = 0.52f; Stout.Spine = 0.78f; Stout.Neck = 0.32f; Stout.Arm = 0.96f; Stout.Hip = 1.f;
			M.Add(TEXT("stout"), Stout);
			FNSBodyShape Tall = Std;                                  // lanky (exec Grell)
			Tall.Leg = 0.74f; Tall.Spine = 0.9f; Tall.Neck = 0.6f; Tall.Arm = 1.06f; Tall.Shoulder = 0.8f;
			M.Add(TEXT("tall"), Tall);
			return M;
		}();
		const FNSBodyShape* S = Shapes.Find(Name);
		return S ? *S : Shapes[TEXT("std")];
	}

	TArray<FName> BodyShapeNames() { return { TEXT("std"), TEXT("stout"), TEXT("tall") }; }

	static float Factor(const FString& N, const FNSBodyShape& S)
	{
		auto Has = [&](const TCHAR* K) { return N.Contains(K); };
		if (N.StartsWith(TEXT("ik_")) || N == TEXT("root")) return 1.f;
		if (N.StartsWith(TEXT("spine_0"))) return Has(TEXT("latissimus")) ? 1.f : S.Spine;
		if (N == TEXT("neck_01") || N == TEXT("neck_02") || N == TEXT("head")) return S.Neck;
		if (N == TEXT("upperarm_l") || N == TEXT("upperarm_r")) return S.Shoulder;     // from the collarbone
		if (N.StartsWith(TEXT("upperarm_")) || N.StartsWith(TEXT("lowerarm_")) || N.StartsWith(TEXT("hand_"))) return S.Arm;
		if (Has(TEXT("metacarpal")) || N.StartsWith(TEXT("index_")) || N.StartsWith(TEXT("middle_")) || N.StartsWith(TEXT("ring_"))
			|| N.StartsWith(TEXT("pinky_")) || N.StartsWith(TEXT("thumb_"))) return S.Hand;
		if (N == TEXT("thigh_l") || N == TEXT("thigh_r")) return S.Hip;                 // hip width
		if (N.StartsWith(TEXT("thigh_")) || N.StartsWith(TEXT("calf_")) || N.StartsWith(TEXT("foot_"))) return S.Leg;
		if (N.StartsWith(TEXT("ball_"))) return S.Foot;
		return 1.f;
	}

	void StyleLocal(const FReferenceSkeleton& Ref, const FNSBodyShape& S, TArray<FTransform>& Out, float& OutPelvisF)
	{
		const TArray<FTransform>& RefLocal = Ref.GetRefBonePose();
		Out = RefLocal;
		TArray<FTransform> CS;
		FAnimationRuntime::FillUpComponentSpaceTransforms(Ref, RefLocal, CS);
		const int32 Pelvis = Ref.FindBoneIndex(TEXT("pelvis"));
		const int32 Thigh = Ref.FindBoneIndex(TEXT("thigh_l"));
		const int32 Foot = Ref.FindBoneIndex(TEXT("foot_l"));
		OutPelvisF = 1.f;
		if (Pelvis != INDEX_NONE && Thigh != INDEX_NONE && Foot != INDEX_NONE)
		{
			// the ankles stay where they are above the floor; the hips come down with the shorter legs
			const float PZ = CS[Pelvis].GetLocation().Z, TZ = CS[Thigh].GetLocation().Z, FZ = CS[Foot].GetLocation().Z;
			const float TZ2 = FZ + S.Leg * (TZ - FZ);
			const float PZ2 = TZ2 + (PZ - TZ) * S.Hip;
			OutPelvisF = PZ > 1.f ? PZ2 / PZ : 1.f;
		}
		for (int32 i = 0; i < Out.Num(); ++i)
		{
			const float F = i == Pelvis ? OutPelvisF : Factor(Ref.GetBoneName(i).ToString(), S);
			Out[i].SetTranslation(RefLocal[i].GetTranslation() * F);
		}
	}
}

// ns.DumpRig: writes Art/rig/rig_<shape>.json (stylized joints in component space) for Tools/gen_people.py
static FAutoConsoleCommandWithWorldAndArgs GNsDumpRig(TEXT("ns.DumpRig"), TEXT("ns.DumpRig: dump the stylized skeletons for the people generator"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		USkeletalMesh* M = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
		if (!M) return;
		const FReferenceSkeleton& Ref = M->GetRefSkeleton();
		for (const FName& Shape : NS::BodyShapeNames())
		{
			TArray<FTransform> Local, CS;
			float PF = 1.f;
			NS::StyleLocal(Ref, NS::BodyShape(Shape), Local, PF);
			FAnimationRuntime::FillUpComponentSpaceTransforms(Ref, Local, CS);
			FString J = FString::Printf(TEXT("{\"shape\":\"%s\",\"pelvisF\":%f,\"bones\":[\n"), *Shape.ToString(), PF);
			for (int32 i = 0; i < CS.Num(); ++i)
			{
				const FVector P = CS[i].GetLocation();
				const FQuat Q = CS[i].GetRotation();
				const int32 Par = Ref.GetParentIndex(i);
				J += FString::Printf(TEXT("%s{\"name\":\"%s\",\"parent\":\"%s\",\"pos\":[%f,%f,%f],\"quat\":[%f,%f,%f,%f]}\n"), i ? TEXT(",") : TEXT(""),
					*Ref.GetBoneName(i).ToString(), Par >= 0 ? *Ref.GetBoneName(Par).ToString() : TEXT(""), P.X, P.Y, P.Z, Q.X, Q.Y, Q.Z, Q.W);
			}
			J += TEXT("]}\n");
			FFileHelper::SaveStringToFile(J, *(FPaths::ProjectDir() / TEXT("Art/rig") / (TEXT("rig_") + Shape.ToString() + TEXT(".json"))));
		}
		UE_LOG(LogNightShift, Warning, TEXT("rig dumped"));
	}));

// ns.DumpAnim: the mannequin's reference skeleton (local transforms) and the idle / walk / jog clips sampled as local
// rotations, for Tools/people: it poses and renders the blueprint people offline exactly as the game will.
static FAutoConsoleCommandWithWorldAndArgs GNsDumpAnim(TEXT("ns.DumpAnim"), TEXT("ns.DumpAnim: dump the reference skeleton and the locomotion clips for the offline people previews"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W) {
		USkeletalMesh* M = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
		if (!M) return;
		const FReferenceSkeleton& Ref = M->GetRefSkeleton();
		const TArray<FTransform>& L = Ref.GetRefBonePose();
		const FString Dir = FPaths::ProjectDir() / TEXT("Art/rig");
		FString J = TEXT("{\"bones\":[\n");
		for (int32 i = 0; i < L.Num(); ++i)
		{
			const FVector P = L[i].GetTranslation();
			const FQuat Q = L[i].GetRotation();
			J += FString::Printf(TEXT("%s{\"name\":\"%s\",\"parent\":%d,\"loc\":[%.6f,%.6f,%.6f],\"quat\":[%.7f,%.7f,%.7f,%.7f]}\n"), i ? TEXT(",") : TEXT(""),
				*Ref.GetBoneName(i).ToString(), Ref.GetParentIndex(i), P.X, P.Y, P.Z, Q.X, Q.Y, Q.Z, Q.W);
		}
		J += TEXT("]}\n");
		FFileHelper::SaveStringToFile(J, *(Dir / TEXT("manny_skeleton.json")));

		struct FClip { const TCHAR* Name; const TCHAR* Path; int32 Samples; };
		static const FClip Clips[] = {
			{ TEXT("idle"), TEXT("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle.MM_Idle"), 24 },
			{ TEXT("walk"), TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Walk/MF_Unarmed_Walk_Fwd.MF_Unarmed_Walk_Fwd"), 32 },
			{ TEXT("jog"), TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd.MF_Unarmed_Jog_Fwd"), 24 },
		};
		TArray<FBoneIndexType> Req;
		for (int32 i = 0; i < Ref.GetNum(); ++i) Req.Add(FBoneIndexType(i));
		FBoneContainer BC(Req, UE::Anim::FCurveFilterSettings(), *M);
		for (const FClip& C : Clips)
		{
			UAnimSequence* S = LoadObject<UAnimSequence>(nullptr, C.Path);
			if (!S) continue;
			const float Len = S->GetPlayLength();
			FString A = FString::Printf(TEXT("{\"name\":\"%s\",\"length\":%.5f,\"frames\":[\n"), C.Name, Len);
			for (int32 f = 0; f < C.Samples; ++f)
			{
				FMemMark Mark(FMemStack::Get());
				FCompactPose Pose;
				Pose.SetBoneContainer(&BC);
				FBlendedCurve Curve;
				Curve.InitFrom(BC);
				UE::Anim::FStackAttributeContainer Attr;
				FAnimationPoseData PD(Pose, Curve, Attr);
				const double T = double(Len) * f / C.Samples;
				S->GetAnimationPose(PD, FAnimExtractContext(T, false));
				A += FString::Printf(TEXT("%s{\"t\":%.5f,\"q\":["), f ? TEXT(",") : TEXT(""), T);
				FVector Pelvis = FVector::ZeroVector, Root = FVector::ZeroVector;
				for (int32 i = 0; i < Ref.GetNum(); ++i)
				{
					const FCompactPoseBoneIndex CI = BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(i));
					const FTransform X = CI.GetInt() != INDEX_NONE ? Pose[CI] : L[i];
					const FQuat Q = X.GetRotation();
					A += FString::Printf(TEXT("%s[%.6f,%.6f,%.6f,%.6f]"), i ? TEXT(",") : TEXT(""), Q.X, Q.Y, Q.Z, Q.W);
					if (Ref.GetBoneName(i) == TEXT("pelvis")) Pelvis = X.GetTranslation();
					if (i == 0) Root = X.GetTranslation();
				}
				A += FString::Printf(TEXT("],\"pelvis\":[%.5f,%.5f,%.5f],\"root\":[%.5f,%.5f,%.5f]}\n"), Pelvis.X, Pelvis.Y, Pelvis.Z, Root.X, Root.Y, Root.Z);
			}
			A += TEXT("]}\n");
			FFileHelper::SaveStringToFile(A, *(Dir / FString::Printf(TEXT("anim_%s.json"), C.Name)));
		}
		UE_LOG(LogNightShift, Warning, TEXT("anim dumped"));
	}));

// ============================================================================================ locomotion
FAnimInstanceProxy* UNSLocoAnim::CreateAnimInstanceProxy() { return new FNSLocoProxy(this); }
void UNSLocoAnim::DestroyAnimInstanceProxy(FAnimInstanceProxy* P) { delete P; }

void FNSLocoProxy::PreUpdate(UAnimInstance* I, float Dt)
{
	FAnimInstanceProxy::PreUpdate(I, Dt);
	const UNSLocoAnim* A = CastChecked<UNSLocoAnim>(I);
	if (!Idle && A->Idle) IdleT = A->IdleOffset;
	Idle = A->Idle; Walk = A->Walk; Jog = A->Jog;
	Speed = A->Speed; LookYaw = A->LookYaw; LookPitch = A->LookPitch; IdleRate = A->IdleRate; ArmSpread = A->ArmSpread; LegSpread = A->LegSpread;
	const USkeletalMeshComponent* C = GetSkelMeshComponent();
	if (C && C->GetSkeletalMeshAsset() && (!bShapeInit || !(Shape == A->ShapeDef)))
	{
		const FReferenceSkeleton& R = C->GetSkeletalMeshAsset()->GetRefSkeleton();
		HeadRef = R.FindBoneIndex(TEXT("head"));
		NeckRef = R.FindBoneIndex(TEXT("neck_02"));
		PelvisRef = R.FindBoneIndex(TEXT("pelvis"));
		ArmRef[0] = R.FindBoneIndex(TEXT("upperarm_l"));
		ArmRef[1] = R.FindBoneIndex(TEXT("upperarm_r"));
		ThighRef[0] = R.FindBoneIndex(TEXT("thigh_l")); ThighRef[1] = R.FindBoneIndex(TEXT("thigh_r"));
		FootRef[0] = R.FindBoneIndex(TEXT("foot_l")); FootRef[1] = R.FindBoneIndex(TEXT("foot_r"));
		Parents.SetNum(R.GetNum());
		for (int32 i = 0; i < R.GetNum(); ++i) Parents[i] = R.GetParentIndex(i);
		Shape = A->ShapeDef;
		bShapeInit = true;
		NS::StyleLocal(R, Shape, StyleLocal, PelvisF);
	}
}

static void Weights(float Speed, float& WIdle, float& WJog)
{
	// idle -> walk over 0..50 cm/s, walk -> jog over 230..380 (cartoon legs are short)
	WIdle = 1.f - FMath::Clamp(Speed / 50.f, 0.f, 1.f);
	WJog = FMath::Clamp((Speed - 230.f) / 150.f, 0.f, 1.f);
}

void FNSLocoProxy::Update(float Dt)
{
	IdleT += Dt * IdleRate;
	if (Walk)
	{
		float WIdle, WJog;
		Weights(Speed, WIdle, WJog);
		const float WalkLen = Walk->GetPlayLength();
		const float JogLen = Jog ? Jog->GetPlayLength() : WalkLen;
		// play rate matches the ground speed so feet don't slide: the stride shrinks with the legs
		const float Native = FMath::Lerp(UNSLocoAnim::WalkNative, UNSLocoAnim::JogNative, WJog) * Shape.Leg;   // a stride is as long as the legs
		const float Rate = FMath::Max(0.45f, Speed / Native);
		const float Len = FMath::Lerp(WalkLen, JogLen, WJog);
		Phase = FMath::Fmod(Phase + Dt * Rate / Len, 1.0);
	}
}

static void Sample(const UAnimSequence* S, double T, FPoseContext& Out)
{
	FAnimationPoseData D(Out);
	S->GetAnimationPose(D, FAnimExtractContext(FMath::Fmod(T, (double)S->GetPlayLength()), false));
	// the clips carry root motion in the root bone: pin it, the actor does the moving
	if (Out.Pose.GetNumBones() > 0) Out.Pose[FCompactPoseBoneIndex(0)].SetTranslation(FVector::ZeroVector);
}

bool FNSLocoProxy::Evaluate(FPoseContext& Output)
{
	if (!Idle)
	{
		Output.ResetToRefPose();
	}
	else
	{
		float WIdle, WJog;
		Weights(Speed, WIdle, WJog);
		Sample(Idle, IdleT, Output);
		if (Walk && WIdle < 1.f)
		{
			FPoseContext Move(this);
			Sample(Walk, Phase * Walk->GetPlayLength(), Move);
			if (Jog && WJog > 0.f)
			{
				FPoseContext J(this);
				Sample(Jog, Phase * Jog->GetPlayLength(), J);
				FAnimationPoseData MD(Move);
				FAnimationRuntime::BlendTwoPosesTogetherInPlace(MD, FAnimationPoseData(J), 1.f - WJog);
			}
			FAnimationPoseData OD(Output);
			FAnimationRuntime::BlendTwoPosesTogetherInPlace(OD, FAnimationPoseData(Move), WIdle);
		}
	}
	const FBoneContainer& BC = Output.Pose.GetBoneContainer();
	// cartoon proportions: animation rotations, stylized bone lengths
	if (StyleLocal.Num() > 0)
	{
		for (FCompactPoseBoneIndex C : Output.Pose.ForEachBoneIndex())
		{
			const int32 M = BC.MakeMeshPoseIndex(C).GetInt();
			if (M <= 0 || !StyleLocal.IsValidIndex(M)) continue;
			FTransform& B = Output.Pose[C];
			if (M == PelvisRef) B.SetTranslation(B.GetTranslation() * PelvisF);
			else B.SetTranslation(StyleLocal[M].GetTranslation());
		}
	}
	// arms held a little out from the body (wide bodies, big hands): a turn about the body's forward axis, applied
	// in component space at the shoulder
	// The same goes for the legs (a wider stance for wide bodies and big shoes), with the feet turned back so the soles
	// stay flat on the floor.
	if ((ArmSpread != 0.f || LegSpread != 0.f) && Parents.Num() > 0)
	{
		auto Spread = [&](int32 Ref, float Deg)
		{
			if (Deg == 0.f || Ref == INDEX_NONE || !Parents.IsValidIndex(Ref)) return;
			const FCompactPoseBoneIndex C = BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Ref));
			if (C.GetInt() == INDEX_NONE) return;
			TArray<int32, TInlineAllocator<16>> Chain;
			for (int32 p = Parents[Ref]; p != INDEX_NONE; p = Parents[p]) Chain.Add(p);
			FQuat ParentCS = FQuat::Identity;
			for (int32 k = Chain.Num() - 1; k >= 0; --k)
			{
				const FCompactPoseBoneIndex PC = BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Chain[k]));
				if (PC.GetInt() != INDEX_NONE) ParentCS = ParentCS * Output.Pose[PC].GetRotation();
			}
			// mesh space: +Y forward, +X the character's left; + about Y swings a hanging limb toward -X
			const FQuat Rcs(FVector::YAxisVector, FMath::DegreesToRadians(Deg));
			FTransform& B = Output.Pose[C];
			B.SetRotation((ParentCS.Inverse() * Rcs * ParentCS * B.GetRotation()).GetNormalized());
		};
		// the wider stance is for walking: standing, the idle clip already plants the feet apart
		float WIdleNow = 1.f, WJogNow = 0.f;
		Weights(Speed, WIdleNow, WJogNow);
		const float LegNow = LegSpread * (1.f - WIdleNow);
		for (int32 s = 0; s < 2; ++s)
		{
			const float Out = s == 0 ? -1.f : 1.f;
			Spread(ArmRef[s], Out * ArmSpread);
			Spread(ThighRef[s], Out * LegNow);
			Spread(FootRef[s], -Out * LegNow);          // after the thigh: its parent chain now includes that turn
		}
	}
	// head turn (the mannequin's head/neck bones run along local X, so a turn is a roll about X)
	auto Turn = [&](int32 Ref, float Yaw, float Pitch) {
		if (Ref == INDEX_NONE) return;
		const FCompactPoseBoneIndex C = BC.MakeCompactPoseIndex(FMeshPoseBoneIndex(Ref));
		if (C.GetInt() == INDEX_NONE) return;
		FTransform& B = Output.Pose[C];
		B.SetRotation(B.GetRotation() * FQuat(FVector::XAxisVector, FMath::DegreesToRadians(Yaw)) * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Pitch)));
	};
	Turn(NeckRef, LookYaw * 0.4f, LookPitch * 0.4f);
	Turn(HeadRef, LookYaw * 0.6f, LookPitch * 0.6f);
	return true;
}

// ============================================================================================ skin
UNSSkin::UNSSkin(const FObjectInitializer& OI) : Super(OI)
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;   // after the driver's animation has finished
	bUseAsyncCooking = true;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CastShadow = true;
}

template <typename T>
static bool ReadArr(const TArray<uint8>& B, int64& Off, TArray<T>& Out, int32 N)
{
	const int64 Bytes = (int64)N * sizeof(T);
	if (Off + Bytes > B.Num()) return false;
	Out.SetNumUninitialized(N);
	FMemory::Memcpy(Out.GetData(), B.GetData() + Off, Bytes);
	Off += Bytes;
	return true;
}

FTransform UNSSkin::BindCS(FName Bone) const
{
	const USkeletalMeshComponent* D = Driver.Get();
	const int32 I = D && D->GetSkeletalMeshAsset() ? D->GetSkeletalMeshAsset()->GetRefSkeleton().FindBoneIndex(Bone) : INDEX_NONE;
	return StyleCS.IsValidIndex(I) ? StyleCS[I] : FTransform::Identity;
}

bool UNSSkin::Load(const FString& Name, USkeletalMeshComponent* InDriver)
{
	Driver = InDriver;
	TArray<uint8> B;
	const FString Path = FPaths::ProjectDir() / TEXT("Art/rig") / (Name + TEXT(".nsm"));
	if (!FFileHelper::LoadFileToArray(B, *Path) || B.Num() < 8 || FMemory::Memcmp(B.GetData(), "NSM1", 4) != 0)
	{
		UE_LOG(LogNightShift, Warning, TEXT("rig mesh missing or bad: %s"), *Path);
		return false;
	}
	int64 Off = 4;
	auto I32 = [&]() { int32 V = 0; if (Off + 4 <= B.Num()) FMemory::Memcpy(&V, B.GetData() + Off, 4); Off += 4; return V; };
	auto F32 = [&]() { float V = 0; if (Off + 4 <= B.Num()) FMemory::Memcpy(&V, B.GetData() + Off, 4); Off += 4; return V; };
	auto Str = [&]() { const int32 L = I32(); FString S = FString(L, (const ANSICHAR*)(B.GetData() + Off)); Off += L; return S; };
	const USkeletalMesh* SM = InDriver ? InDriver->GetSkeletalMeshAsset() : nullptr;
	if (!SM) return false;
	const FReferenceSkeleton& Ref = SM->GetRefSkeleton();

	const int32 NB = I32();
	TArray<FString> BoneNames;
	for (int32 i = 0; i < NB; ++i) BoneNames.Add(Str());
	const int32 NS = I32();
	Sections.SetNum(NS);
	for (int32 s = 0; s < NS; ++s)
	{
		FSection& S = Sections[s];
		const int32 RawMat = I32();
		S.bRigid = (RawMat & 0x100) != 0;          // flag set by Tools/people/nsm.py for parts that never bend
		S.Mat = RawMat & 0xFF;
		const int32 NV = I32(), NI = I32();
		TArray<FVector2f> UV2;
		if (!ReadArr(B, Off, S.Pos, NV) || !ReadArr(B, Off, S.Nrm, NV) || !ReadArr(B, Off, S.Col, NV) || !ReadArr(B, Off, UV2, NV)
			|| !ReadArr(B, Off, S.Bones, NV * 4) || !ReadArr(B, Off, S.Weights, NV * 4) || !ReadArr(B, Off, S.Idx, NI))
		{
			UE_LOG(LogNightShift, Warning, TEXT("rig mesh truncated: %s"), *Path);
			return false;
		}
		// file colours are sRGB bytes RGB + AO in A. memcpy filled FColor's BGRA layout: swap back, then store LINEAR
		// bytes (the procedural mesh vertex colour reaches the shader as-is, unlike imported static meshes)
		for (FColor& C : S.Col)
		{
			const FColor Srgb(C.B, C.G, C.R, C.A);
			FColor Lin = FLinearColor(Srgb).ToFColor(false);
			Lin.A = Srgb.A;
			C = Lin;
		}
		S.UV.SetNum(NV);
		for (int32 v = 0; v < NV; ++v) S.UV[v] = FVector2D(UV2[v]);
	}
	// optional extras: the body shape the mesh was modelled for, and the eyes
	Profile = TEXT("std");
	Shape = NS::BodyShape(Profile);
	ScaleHint = 1.f;
	ArmSpread = 0.f;
	Eyes.Reset();
	if (Off + 4 <= B.Num() && FMemory::Memcmp(B.GetData() + Off, "EXT2", 4) == 0)
	{
		// blueprint people (Tools/people): the proportions travel with the mesh, so a new body type needs no code
		Off += 4;
		Profile = FName(*Str());
		Shape.Leg = F32(); Shape.Spine = F32(); Shape.Neck = F32(); Shape.Arm = F32(); Shape.Hand = F32(); Shape.Hip = F32(); Shape.Shoulder = F32();
		Shape.Foot = F32();
		ScaleHint = F32();
		ArmSpread = F32();
		Height = F32();
		BindArmRaise = F32();
		LegSpread = F32();
		const int32 NE = I32();
		for (int32 e = 0; e < NE; ++e)
		{
			FEye E;
			E.Pos.X = F32(); E.Pos.Y = F32(); E.Pos.Z = F32();
			E.Radius = F32(); E.Pupil = F32();
			E.Dir.X = F32(); E.Dir.Y = F32(); E.Dir.Z = F32();
			E.Lid = F32();
			E.LidColor.R = F32(); E.LidColor.G = F32(); E.LidColor.B = F32();
			Eyes.Add(E);
		}
	}
	else if (Off + 4 <= B.Num() && FMemory::Memcmp(B.GetData() + Off, "EXT1", 4) == 0)
	{
		Off += 4;
		Profile = FName(*Str());
		const int32 NE = I32();
		for (int32 e = 0; e < NE; ++e)
		{
			FEye E;
			E.Pos.X = F32(); E.Pos.Y = F32(); E.Pos.Z = F32();
			E.Radius = F32(); E.Pupil = F32();
			E.Dir.X = F32(); E.Dir.Y = F32(); E.Dir.Z = F32();
			Eyes.Add(E);
		}
		Shape = NS::BodyShape(Profile);
	}
	// bind pose = the stylized skeleton for that body shape
	TArray<FTransform> Local;
	float PF = 1.f;
	NS::StyleLocal(Ref, Shape, Local, PF);
	if (BindArmRaise != 0.f)
	{
		// Blueprint bodies are modelled with the arms lifted further from the sides than the mannequin's A-pose (so a
		// chunky sleeve does not touch the chest and get meshed into it): bind them in that same pose.
		TArray<FTransform> CS0;
		FAnimationRuntime::FillUpComponentSpaceTransforms(Ref, Local, CS0);
		for (int32 s = 0; s < 2; ++s)
		{
			const int32 Bi = Ref.FindBoneIndex(s == 0 ? TEXT("upperarm_l") : TEXT("upperarm_r"));
			const int32 Pi = Bi != INDEX_NONE ? Ref.GetParentIndex(Bi) : INDEX_NONE;
			if (Pi == INDEX_NONE) continue;
			const FQuat ParentCS = CS0[Pi].GetRotation();
			const FQuat Rcs(FVector::YAxisVector, FMath::DegreesToRadians(s == 0 ? -BindArmRaise : BindArmRaise));
			Local[Bi].SetRotation((ParentCS.Inverse() * Rcs * ParentCS * Local[Bi].GetRotation()).GetNormalized());
		}
	}
	FAnimationRuntime::FillUpComponentSpaceTransforms(Ref, Local, StyleCS);
	BoneMap.SetNum(NB);
	RefInv.SetNum(NB);
	for (int32 i = 0; i < NB; ++i)
	{
		BoneMap[i] = Ref.FindBoneIndex(FName(*BoneNames[i]));
		RefInv[i] = BoneMap[i] != INDEX_NONE ? FMatrix44f(StyleCS[BoneMap[i]].ToMatrixWithScale().Inverse()) : FMatrix44f::Identity;
		if (BoneMap[i] == INDEX_NONE) UE_LOG(LogNightShift, Warning, TEXT("%s: bone %s not on the driver"), *Name, *BoneNames[i]);
	}
	Mats.SetNum(NB);
	static const TCHAR* MatNames[] = { TEXT("MI_VC_Matte"), TEXT("MI_VC_Gloss"), TEXT("MI_VC_Glow"), TEXT("MI_VC_Hazard"), TEXT("MI_VC_Skin"), TEXT("MI_VC_Cloth") };
	int32 NSkinned = 0, NRigid = 0;
	for (int32 s = 0; s < Sections.Num(); ++s)
	{
		FSection& S = Sections[s];
		const int32 NV = S.Pos.Num();
		S.OutPos.SetNum(NV);
		S.OutNrm.SetNum(NV);
		for (int32 v = 0; v < NV; ++v) { S.OutPos[v] = FVector(S.Pos[v]); S.OutNrm[v] = FVector(S.Nrm[v]); }
		UMaterialInterface* Mat = NS::Mat(MatNames[FMath::Clamp(S.Mat, 0, 5)]);
		if (!Mat) Mat = NS::Mat(TEXT("MI_VC_Matte"));
		const int32 RigidBone = (S.bRigid && S.Bones.Num() > 0 && BoneMap.IsValidIndex(S.Bones[0])) ? BoneMap[S.Bones[0]] : INDEX_NONE;
		if (RigidBone != INDEX_NONE && GetOwner())
		{
			// The head never bends: nearly half the vertices, and no reason to re-skin them every frame. It becomes its
			// own mesh attached to the bone, placed so that its bind-pose vertices land where skinning would put them.
			if (!Rigid)
			{
				Rigid = NewObject<UProceduralMeshComponent>(GetOwner());
				Rigid->SetupAttachment(InDriver, Ref.GetBoneName(RigidBone));
				Rigid->RegisterComponent();
				Rigid->SetRelativeTransform(StyleCS[RigidBone].Inverse());
				Rigid->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Rigid->SetCastShadow(true);
			}
			Rigid->CreateMeshSection(NRigid, S.OutPos, S.Idx, S.OutNrm, S.UV, S.Col, TArray<FProcMeshTangent>(), false);
			Rigid->SetMaterial(NRigid, Mat);
			S.SectionIndex = NRigid++;
			continue;
		}
		S.bRigid = false;
		S.SectionIndex = NSkinned++;
		CreateMeshSection(S.SectionIndex, S.OutPos, S.Idx, S.OutNrm, S.UV, S.Col, TArray<FProcMeshTangent>(), false);
		SetMaterial(S.SectionIndex, Mat);
	}
	SyncRigid();
	bLoaded = true;
	Skin();
	return true;
}

void UNSSkin::SyncRigid()
{
	if (!Rigid) return;
	Rigid->SetVisibility(IsVisible());
	Rigid->bHiddenInSceneCapture = bHiddenInSceneCapture;
	Rigid->bVisibleInSceneCaptureOnly = bVisibleInSceneCaptureOnly;
	Rigid->MarkRenderStateDirty();
}

void UNSSkin::OnVisibilityChanged()
{
	Super::OnVisibilityChanged();
	if (Rigid) Rigid->SetVisibility(IsVisible());
}

void UNSSkin::TickComponent(float Dt, ELevelTick Type, FActorComponentTickFunction* Fn)
{
	Super::TickComponent(Dt, Type, Fn);
	if (!bLoaded || bOnDemand || !IsVisible()) return;
	++Frames;
	// off screen: don't bother (the bounds still follow the actor, so it comes back the moment it's seen)
	if (Frames > 3 && !WasRecentlyRendered(0.3f)) return;
	// far away: every 2nd / 3rd frame is plenty
	const APlayerCameraManager* Cam = GetWorld()->GetFirstPlayerController() ? GetWorld()->GetFirstPlayerController()->PlayerCameraManager : nullptr;
	const float D = Cam ? FVector::Dist(Cam->GetCameraLocation(), GetComponentLocation()) : 0.f;
	const int32 Every = D > 1800.f ? 3 : D > 900.f ? 2 : 1;
	if ((Frames + Stagger) % Every != 0) return;
	Skin();
}

void UNSSkin::Skin()
{
	USkeletalMeshComponent* D = Driver.Get();
	if (!D) return;
	const TArray<FTransform>& CS = D->GetComponentSpaceTransforms();
	for (int32 i = 0; i < Mats.Num(); ++i)
	{
		Mats[i] = (BoneMap[i] != INDEX_NONE && CS.IsValidIndex(BoneMap[i]))
			? RefInv[i] * FMatrix44f(CS[BoneMap[i]].ToMatrixWithScale()) : FMatrix44f::Identity;
	}
	for (int32 s = 0; s < Sections.Num(); ++s)
	{
		FSection& S = Sections[s];
		if (S.bRigid) continue;                    // rides its bone
		const int32 NV = S.Pos.Num();
		const int32 Chunk = 2048;
		ParallelFor((NV + Chunk - 1) / Chunk, [&](int32 c) {
			const int32 V0 = c * Chunk, V1 = FMath::Min(NV, V0 + Chunk);
			for (int32 v = V0; v < V1; ++v)
			{
				FVector3f P(0), N(0);
				for (int32 k = 0; k < 4; ++k)
				{
					const float W = S.Weights[v * 4 + k];
					if (W <= 0.f) continue;
					const FMatrix44f& M = Mats[S.Bones[v * 4 + k]];
					P += M.TransformPosition(S.Pos[v]) * W;
					N += M.TransformVector(S.Nrm[v]) * W;
				}
				S.OutPos[v] = FVector(P);
				S.OutNrm[v] = FVector(N.GetSafeNormal());
			}
		});
		UpdateMeshSection(S.SectionIndex, S.OutPos, S.OutNrm, S.UV, S.Col, TArray<FProcMeshTangent>());
	}
}

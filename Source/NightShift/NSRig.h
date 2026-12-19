#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "ProceduralMeshComponent.h"
#include "NSRig.generated.h"

class UAnimSequence;
class USkeletalMeshComponent;

/** Cartoon proportions on the realistic mannequin skeleton: every bone's local offset is scaled by a per-part factor
 *  (short legs, short torso, stubby neck, long noodle arms, big hands). Animations keep their rotations; translations
 *  come from this stylized skeleton (a simple same-hierarchy retarget). Tools/gen_people.py models the bodies around
 *  the same stylized joints (dumped by ns.DumpRig). */
struct FNSBodyShape
{
	float Leg = 0.62f, Spine = 0.82f, Neck = 0.45f, Arm = 1.f, Hand = 1.35f, Hip = 0.9f, Shoulder = 0.85f;
	float Foot = 1.f;            // ankle -> ball of the foot
	bool operator==(const FNSBodyShape& O) const
	{
		return Leg == O.Leg && Spine == O.Spine && Neck == O.Neck && Arm == O.Arm && Hand == O.Hand && Hip == O.Hip && Shoulder == O.Shoulder && Foot == O.Foot;
	}
};

namespace NS
{
	const FNSBodyShape& BodyShape(FName Name);     // std, stout, tall, alien
	TArray<FName> BodyShapeNames();
	/** Stylized local ref pose for Shape; OutPelvisF scales the pelvis translation (it sinks with the legs). */
	void StyleLocal(const FReferenceSkeleton& Ref, const FNSBodyShape& Shape, TArray<FTransform>& OutLocal, float& OutPelvisF);
}

/** Native locomotion: blends idle / walk / jog by speed (phase-synced, root motion stripped), restyles the bones to
 *  the body shape, turns the head. No anim blueprint: the proxy evaluates the sequences itself. */
UCLASS(Transient)
class NIGHTSHIFT_API UNSLocoAnim : public UAnimInstance
{
	GENERATED_BODY()
public:
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Idle;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Walk;
	UPROPERTY(Transient) TObjectPtr<UAnimSequence> Jog;
	float Speed = 0.f;          // cm/s along the ground
	float LookYaw = 0.f;        // degrees, + = character's left
	float LookPitch = 0.f;
	float IdleRate = 1.f;
	float IdleOffset = 0.f;     // so a crowd doesn't breathe in unison
	FNSBodyShape ShapeDef;      // the proportions the body was modelled for (from its .nsm)
	float ArmSpread = 0.f;      // degrees the upper arms are held out from the body (wide bodies, big hands)
	float LegSpread = 0.f;      // degrees the legs are set apart (a wider stance; the soles stay flat)
	static constexpr float WalkNative = 295.f;   // MF_Unarmed_Walk_Fwd root speed (realistic legs)
	static constexpr float JogNative = 590.f;
protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* P) override;
};

struct FNSLocoProxy : public FAnimInstanceProxy
{
	FNSLocoProxy(UAnimInstance* I) : FAnimInstanceProxy(I) {}
	virtual void PreUpdate(UAnimInstance* I, float Dt) override;
	virtual void Update(float Dt) override;
	virtual bool Evaluate(FPoseContext& Output) override;

	UAnimSequence* Idle = nullptr;
	UAnimSequence* Walk = nullptr;
	UAnimSequence* Jog = nullptr;
	float Speed = 0.f, LookYaw = 0.f, LookPitch = 0.f, IdleRate = 1.f, ArmSpread = 0.f, LegSpread = 0.f;
	double IdleT = 0.0, Phase = 0.0;
	int32 HeadRef = INDEX_NONE, NeckRef = INDEX_NONE, PelvisRef = INDEX_NONE, ArmRef[2] = { INDEX_NONE, INDEX_NONE };
	int32 ThighRef[2] = { INDEX_NONE, INDEX_NONE }, FootRef[2] = { INDEX_NONE, INDEX_NONE };
	FNSBodyShape Shape;
	bool bShapeInit = false;
	TArray<int32> Parents;
	TArray<FTransform> StyleLocal;
	float PelvisF = 1.f;
};

/** A cartoon body skinned on the CPU to a (hidden) animated mannequin. Loads Art/rig/<Name>.nsm (Tools/gen_people.py):
 *  sections per material, up to 4 bone weights per vertex, and an EXT block with the body shape and the eyes. */
UCLASS()
class NIGHTSHIFT_API UNSSkin : public UProceduralMeshComponent
{
	GENERATED_BODY()
public:
	UNSSkin(const FObjectInitializer& OI);
	bool Load(const FString& Name, USkeletalMeshComponent* InDriver);
	virtual void TickComponent(float Dt, ELevelTick Type, FActorComponentTickFunction* Fn) override;
	void Skin();
	/** Only skin when asked (the true forms: the Polaroid skins them right before it captures). */
	bool bOnDemand = false;

	struct FEye
	{
		FVector Pos; float Radius = 6.f; float Pupil = 1.6f; FVector Dir = FVector(0, 1, 0);
		float Lid = -1.f;                       // resting openness of the eyelid, 0 shut .. 1 wide (< 0: no lid)
		FLinearColor LidColor = FLinearColor(0.8f, 0.55f, 0.4f);
	};
	FName Profile = TEXT("std");
	FNSBodyShape Shape;          // the stylized skeleton the mesh was modelled on
	float ScaleHint = 1.f;       // uniform scale that brings the body to its intended height
	float ArmSpread = 0.f, LegSpread = 0.f;
	float Height = 150.f;        // top of the head (no hat) above the feet in the bind pose, cm, before ScaleHint
	float BindArmRaise = 0.f;    // the mesh was modelled with its arms this many degrees further out than the A-pose
	TArray<FEye> Eyes;           // mesh space, stylized bind pose
	/** Component-space bind transform of a bone of the stylized skeleton (for attaching things in bind space). */
	FTransform BindCS(FName Bone) const;
	/** Parts that never bend (the head) are not skinned: they are their own mesh riding their bone. Call this after
	 *  changing this component's scene-capture flags so that mesh follows suit. */
	void SyncRigid();
	virtual void OnVisibilityChanged() override;
private:
	struct FSection
	{
		int32 Mat = 0;
		TArray<FVector3f> Pos, Nrm;
		TArray<FColor> Col;
		TArray<FVector2D> UV;
		TArray<uint8> Bones;       // 4 per vertex, index into BoneMap
		TArray<float> Weights;     // 4 per vertex
		TArray<int32> Idx;
		TArray<FVector> OutPos, OutNrm;
		bool bRigid = false;       // every vertex rides one bone: drawn by the Rigid mesh, never re-skinned
		int32 SectionIndex = 0;
	};
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Rigid;
	TArray<FSection> Sections;
	TArray<int32> BoneMap;         // file bone -> driver mesh bone index
	TArray<FMatrix44f> RefInv;     // per file bone
	TArray<FMatrix44f> Mats;
	TArray<FTransform> StyleCS;    // stylized bind pose, component space, per driver bone
	TWeakObjectPtr<USkeletalMeshComponent> Driver;
	bool bLoaded = false;
	int32 Frames = 0;
	int32 Stagger = FMath::Rand() % 3;
};

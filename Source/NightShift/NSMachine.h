#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NSMachine.generated.h"

class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UAudioComponent;
class UPointLightComponent;
class UMaterialInterface;
class UStaticMesh;
class FJsonObject;

/** A machine put together from data: Data/machines/<file>.json, the entry <kind> (Kind = "file/kind").
 *  - parts: meshes (generated SM_*, or engine shapes in a flat colour) that spin, slide, rock, shake, pulse or blink,
 *    timed on the machine's cycle (a window of it) or steadily; repeated in a row; attached to each other.
 *  - flows: things riding a path through it (seeds, flakes, bottles, buckets on a chain), steadily or one step a
 *    cycle, changing look along the way (an empty bottle, then full, then capped).
 *  - fx: puffs (steam, powder, mist), drips and pours.
 *  - sounds at points in the cycle, or looping; lights that flicker or blink.
 *  All in the machine's own frame: cm, X forward, Y right, Z up, the floor under it at z 0. docs/MACHINES.md has the
 *  format. `ns.Machines reload` rebuilds every machine from the files while the game runs. */
UCLASS()
class NIGHTSHIFT_API ANSMachine : public AActor
{
	GENERATED_BODY()
public:
	ANSMachine();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;

	/** "file/kind": the entry <kind> in Data/machines/<file>.json. */
	UPROPERTY(EditAnywhere) FString Kind;
	/** Seconds on its clock (two of a kind don't thump in step). */
	UPROPERTY(EditAnywhere) float PhaseOffset = 0.f;
	/** Further than this from the player (cm) it stops animating and goes quiet. */
	UPROPERTY(EditAnywhere) float ActiveRange = 4200.f;

	/** (Re)make everything from the file. */
	void Build();
	/** Forget the cached files and rebuild every machine in the world. */
	static int32 ReloadAll(UWorld* W);
	/** Where the machine is in its cycle, 0..1. */
	float CyclePhase() const;

private:
	enum class EProf : uint8 { Press, Saw, Hold, Bounce, Sine, Step };
	struct FTiming
	{
		EProf Prof = EProf::Press;
		float From = 0.f, To = 1.f, Hz = 0.f, Shift = 0.f, EaseIn = 0.3f, EaseOut = 0.3f;
		bool bWindow = false;
		float Eval(float P, float Time) const;
		float Gate(float P) const;           // 1 inside the window (soft edges), 0 outside; 1 with no window
	};
	struct FPart
	{
		USceneComponent* C = nullptr;          // a mesh, or an empty pivot other parts hang off
		FVector Loc = FVector::ZeroVector, Scale = FVector::OneVector;
		FQuat Rot = FQuat::Identity;
		FVector SpinAxis = FVector::ZeroVector; float SpinRate = 0.f, SpinAngle = 0.f; FTiming SpinT;
		FVector Move = FVector::ZeroVector; FTiming MoveT;
		FVector RockAxis = FVector::ZeroVector; float RockAngle = 0.f, Jitter = 0.f; FTiming RockT;
		FVector Pulse = FVector::ZeroVector; FTiming PulseT;
		float Shake = 0.f; FTiming ShakeT;
		bool bBlink = false; FTiming BlinkT;
		float Seed = 0.f;
		bool bAnimated = false;
	};
	struct FLayer
	{
		UInstancedStaticMeshComponent* ISM = nullptr;
		float S0 = -1e9f, S1 = 1e9f;
		FVector Offset = FVector::ZeroVector, Scale = FVector::OneVector;
		FQuat Rot = FQuat::Identity;
	};
	struct FFlow
	{
		TArray<FVector> Pts;
		TArray<float> Cum;
		float Len = 0.f;
		bool bLoop = false, bAlign = false, bRandomYaw = false;
		FVector Side = FVector::ZeroVector;     // align: keep the items' Y on this axis (things on a belt round pulleys)
		float Speed = 0.f, Pitch = 0.f, Gap = 20.f, Dist = 0.f, Tumble = 0.f, Grow = 0.f, Shrink = 0.f, Seed = 0.f;
		FTiming T;                 // the moving window (steady flows move only in it, stepping flows step in it)
		FVector Jitter = FVector::ZeroVector;
		TArray<FLayer> Layers;
		FVector At(float S, FVector* Dir = nullptr) const;
	};
	struct FFx
	{
		enum class EKind : uint8 { Puff, Drip, Stream } Kind = EKind::Puff;
		UInstancedStaticMeshComponent* ISM = nullptr;
		UStaticMeshComponent* Beam = nullptr;
		FVector At = FVector::ZeroVector, Dir = FVector::UpVector, End = FVector::ZeroVector;
		float Speed = 60.f, Spread = 12.f, Rate = 4.f, Life = 1.2f, Size0 = 0.05f, Size1 = 0.2f, Gravity = 0.f, Drag = 0.f;
		float Radius = 0.f, KillZ = -1e9f, Width = 4.f, Wobble = 0.1f, Acc = 0.f;
		int32 Burst = 0, Max = 60;
		bool bWasIn = false;
		FTiming T;
		struct FP { FVector P, V; float Age, Life, S; };
		TArray<FP> Live;
	};
	struct FSnd
	{
		FString Name;
		FVector At = FVector::ZeroVector;
		float T = 0.f, Volume = 0.5f, Pitch = 1.f, Range = 1800.f, PitchJit = 0.f;
		bool bLoop = false;
		UAudioComponent* AC = nullptr;
	};
	struct FLight
	{
		UPointLightComponent* L = nullptr;
		float Cd = 10.f, Flicker = 0.f, Seed = 0.f;
		bool bBlink = false; FTiming BlinkT;
	};

	TArray<FPart> Parts;
	TArray<FFlow> Flows;
	TArray<FFx> Fx;
	TArray<FSnd> Sounds;
	TArray<FLight> Lights;
	/** Everything made for the parts and effects (kept alive here; the structs above only point at them). */
	UPROPERTY() TArray<TObjectPtr<UObject>> Made;
	UPROPERTY() TMap<FString, TObjectPtr<UMaterialInterface>> MatCache;
	float Period = 4.f, Clock = 0.f, PrevPhase = 0.f;
	bool bActive = true, bBuilt = false, bWasSeen = false;

	UMaterialInterface* FlatMat(const FString& Hex, float Rough, float Glow);
	UStaticMesh* MeshOf(const TSharedPtr<FJsonObject>& O, FVector& ShapeScale) const;
	FTiming ReadTiming(const TSharedPtr<FJsonObject>& O, EProf Default) const;
	void ReadPart(const TSharedPtr<FJsonObject>& O, TMap<FString, USceneComponent*>& Ids);
	void ReadFlow(const TSharedPtr<FJsonObject>& O);
	void ReadFx(const TSharedPtr<FJsonObject>& O);
	void ReadSound(const TSharedPtr<FJsonObject>& O);
	void ReadLight(const TSharedPtr<FJsonObject>& O, TMap<FString, USceneComponent*>& Ids);
	void Clear();
	void SetActive(bool bOn);
	void TickParts(float Dt, float P);
	void TickFlows(float Dt, float P);
	void TickFx(float Dt, float P);
	void TickSounds(float P);
	void TickLights(float P);
};

/** A strip curtain (the plastic strips hung across a doorway in a food plant). Strips swing out of the way of whoever
 *  walks through (the janitor, the people) and settle back. No collision: you walk through it. Spans local Y
 *  (Width, centred on the actor), hanging from Height down to the floor; the doorway faces +-X. */
UCLASS()
class NIGHTSHIFT_API ANSStripCurtain : public AActor
{
	GENERATED_BODY()
public:
	ANSStripCurtain();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) float Width = 300.f;
	UPROPERTY(EditAnywhere) float Height = 320.f;
	UPROPERTY(EditAnywhere) float StripWidth = 22.f;
	UPROPERTY(EditAnywhere) FLinearColor Color = FLinearColor(0.56f, 0.72f, 0.78f);
	/** How much you can't see through them (M_Plastic). */
	UPROPERTY(EditAnywhere) float Opacity = 0.4f;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Strips;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Bar;
private:
	TArray<float> Ang, Vel;
	float T = 0.f, Rustle = 0.f;
};

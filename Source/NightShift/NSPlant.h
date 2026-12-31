#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NSInteract.h"
#include "NSPlant.generated.h"

class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UTextRenderComponent;
class ANSGrinder;
class ANSMixer;

// ============================================================================================ cow
UENUM()
enum class ENSCowState : uint8 { Penned, Grabbed, Dropping, Loose };

/** A cute cow assembled from its generated parts. Idles in its stall (breathes, eats, swishes), flails when the claw
 *  takes it, wanders when loose. */
UCLASS()
class NIGHTSHIFT_API ANSCow : public AActor
{
	GENERATED_BODY()
public:
	ANSCow();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> BodyPivot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Head;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Tail;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LegFL;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LegFR;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LegBL;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LegBR;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> EarTag;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UTextRenderComponent> TagText;

	UPROPERTY(EditAnywhere) bool bLoose = false;
	/** The number on her ear tag (0: pick one). She's also tagged "cow:<n>" so quests can ask for her photo. */
	UPROPERTY(EditAnywhere) int32 Tag = 0;
	/** Wears a transmitter only the Polaroid can see. */
	UPROPERTY(EditAnywhere) bool bWired = false;
	/** Never goes on the line (the claw skips her). */
	bool bKeep = false;
	UPROPERTY(EditAnywhere) float WanderRadius = 350.f;
	UPROPERTY(EditAnywhere) bool bPopIn = false;

	ENSCowState State = ENSCowState::Penned;
	/** Being led: walks along behind this actor instead of wandering. */
	TWeakObjectPtr<AActor> FollowTarget;
	void SetHome(const FVector& H) { Home = H; WanderTarget = H; }
	void Grab();
	void Drop(ANSGrinder* Into);
	FVector Vel = FVector::ZeroVector;

private:
	float T = 0.f, Phase = 0.f, PopT = 1.f, EatT = 0.f, LookYaw = 0.f, LookTarget = 0.f, NextLook = 0.f;
	FVector Home, WanderTarget;
	float WalkAmt = 0.f, WalkT = 0.f, PauseT = 0.f, MooT = 0.f;
	TWeakObjectPtr<ANSGrinder> Grinder;
	void PoseLegs(float Swing, float Flail);
};

// ============================================================================================ pens
/** Rows of stalls with troughs and rails, filled with cows. The claw takes cows from here; stalls refill. */
UCLASS()
class NIGHTSHIFT_API ANSCowPens : public AActor
{
	GENERATED_BODY()
public:
	ANSCowPens();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;

	UPROPERTY(EditAnywhere) int32 Rows = 3;
	UPROPERTY(EditAnywhere) int32 Cols = 9;
	UPROPERTY(EditAnywhere) float StallWidth = 150.f;     // along X
	UPROPERTY(EditAnywhere) float RowPitch = 420.f;       // along -Y (rows go away from the aisle)
	UPROPERTY(EditAnywhere) float Refill = 7.f;
	/** The one head office wants kept off the line (Data/quests/cow221.json): her ear tag and stall. */
	UPROPERTY(EditAnywhere) int32 KeepTag = 221;
	UPROPERTY(EditAnywhere) int32 KeepRow = 2;
	UPROPERTY(EditAnywhere) int32 KeepCol = 10;
	UPROPERTY(EditAnywhere) bool bKeepWired = true;

	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Rails;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Troughs;

	/** A random penned cow (not the ones nearest the aisle every time). */
	ANSCow* PickCow();
	/** Empty a stall (its cow vanishes) and keep it empty. Returns the stall's world location. */
	FVector ReserveStall(int32 Row, int32 Col);

private:
	struct FStall { FVector Loc; TWeakObjectPtr<ANSCow> Cow; float Empty = 0.f; bool bReserved = false; };
	TArray<FStall> Stalls;
	TSet<int32> UsedTags;
	FRandomStream TagRng = FRandomStream(2210);
	FVector StallLoc(int32 R, int32 C) const;
	ANSCow* SpawnCow(const FVector& Loc, bool bPop, int32 Tag = 0, bool bKeep = false);
	int32 NextTag();
};

// ============================================================================================ claw
UENUM()
enum class ENSClawStep : uint8 { Wait, ToCow, Lower, Close, Raise, ToGrinder, LowerDrop, Open, RaiseEmpty };

/** Overhead bridge crane: bridge rolls along X, trolley along Y, the claw on a cable. Picks cows, drops them in
 *  the grinder. Actor origin = floor under the start of the -Y rail. */
UCLASS()
class NIGHTSHIFT_API ANSClaw : public AActor
{
	GENERATED_BODY()
public:
	ANSClaw();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override { Super::BeginPlay(); OnConstruction(GetActorTransform()); }
	virtual void Tick(float Dt) override;

	UPROPERTY(EditAnywhere) float RailLength = 4600.f;
	UPROPERTY(EditAnywhere) float Span = 2200.f;
	UPROPERTY(EditAnywhere) float RailZ = 1050.f;
	UPROPERTY(EditAnywhere) float ClawScale = 1.5f;
	UPROPERTY(EditAnywhere) float WaitTime = 2.5f;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSCowPens> Pens;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSGrinder> Grinder;

	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RailA;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RailB;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Bridge;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> BridgeBeam;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> BridgeStripe;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Trolley;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Cable;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> HubRoot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Hub;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Prong0;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Prong1;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Prong2;

	/** Take this next instead of a cow (the scene uses it). */
	void GrabTarget(AActor* A) { ScriptTarget = A; }
	AActor* GetHeld() const { return Held.Get(); }

private:
	TWeakObjectPtr<AActor> ScriptTarget;
	ENSClawStep Step = ENSClawStep::Wait;
	float StepT = 0.f;
	FVector Pos;                  // local: x along rails, y across, z = hub top height
	FVector From, To;
	float Grip = 0.f;             // 0 open, 1 closed
	TWeakObjectPtr<AActor> Held;
	void Go(ENSClawStep S, const FVector& Target);
	void Apply();
	float TravelZ() const { return RailZ - 260.f; }
};

// ============================================================================================ grinder
UCLASS()
class NIGHTSHIFT_API ANSGrinder : public AActor
{
	GENERATED_BODY()
public:
	ANSGrinder();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override { Super::BeginPlay(); OnConstruction(GetActorTransform()); }
	virtual void Tick(float Dt) override;

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> ShakeRoot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RollerA;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> RollerB;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Blobs;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Lamp;
	/** Stands in for the (shaking) body on the navmesh. */
	UPROPERTY(VisibleAnywhere) TObjectPtr<class UBoxComponent> NavBlock;

	/** Where a dropped cow is swallowed (world Z). */
	float EatZ() const { return GetActorLocation().Z + 470.f; }
	FVector Mouth() const { return GetActorLocation() + FVector(0, 0, 640.f); }
	void Eat(AActor* Victim);

private:
	float T = 0.f, Grind = 0.f, SpinA = 0.f, EmitAcc = 0.f;
	/** A blob of meat in flight; gone once it falls back below KillZ (into the hopper, into the pump's funnel). */
	struct FBlob { FVector P, V; float Life; float S; float KillZ; };
	TArray<FBlob> Live;
	void Emit(const FVector& P, const FVector& V, float Size, float KillZ);
};

// ============================================================================================ chemicals
/** The mixing tank: spinning paddle, a bobbing goo surface with bubbles. Catches the vats' chemicals; a pump on its
 *  motor (a level prop) sends the mix to the filling line's chemical filler. */
UCLASS()
class NIGHTSHIFT_API ANSMixer : public AActor
{
	GENERATED_BODY()
public:
	ANSMixer();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override { Super::BeginPlay(); OnConstruction(GetActorTransform()); }
	virtual void Tick(float Dt) override;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Tank;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Paddle;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Goo;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Bubbles;
	FVector Surface() const { return GetActorLocation() + FVector(0, 0, GooZ); }
	void Splash(float Amount) { SplashAmt = FMath::Min(1.5f, SplashAmt + Amount); }
	float GooZ = 285.f;
private:
	float T = 0.f, SplashAmt = 0.f;
	struct FBubble { FVector P; float S, Age, Life; };
	TArray<FBubble> Bub;
};

/** A chemical drum on a stand that tips and pours a green stream into the mixer, on a cycle. */
UCLASS()
class NIGHTSHIFT_API ANSVat : public AActor
{
	GENERATED_BODY()
public:
	ANSVat();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override { Super::BeginPlay(); OnConstruction(GetActorTransform()); }
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) float Period = 11.f;
	UPROPERTY(EditAnywhere) float PhaseOffset = 0.f;
	UPROPERTY(EditAnywhere) FLinearColor Tint = FLinearColor::White;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSMixer> Mixer;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Stand;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Pivot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Vat;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Stream;
private:
	float T = 0.f;
};

/** The filling line. The belt indexes one can (Pitch) at a time and stops; at every stop the stations dose the can
 *  under them: the chemical (piped from the mixer), flavour powder, a dab of meat (piped from the grinder), the lid.
 *  Empty cans slide out of the hopper (SM_CanHopper) down its chute onto the belt's first edge; full ones go out
 *  through the strip curtain in the wall at ExitX. Actor-local cm along +X, belt top at z 90; the station positions
 *  snap to the stops (70 apart counting from ChemX). The machines themselves are level props (build_plant.py
 *  filling_line); heights here match their meshes (gen_meshes.py). Ported in web/js/plant.js CanLine. */
UCLASS()
class NIGHTSHIFT_API ANSCanLine : public AActor
{
	GENERATED_BODY()
public:
	ANSCanLine();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override { Super::BeginPlay(); OnConstruction(GetActorTransform()); }
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) int32 Segments = 14;
	UPROPERTY(EditAnywhere) float Pitch = 70.f;
	UPROPERTY(EditAnywhere) float MoveTime = 0.5f;
	UPROPERTY(EditAnywhere) float DwellTime = 0.6f;
	UPROPERTY(EditAnywhere) float ChemX = 1600.f;
	UPROPERTY(EditAnywhere) float PowderX = 1950.f;
	UPROPERTY(EditAnywhere) float MeatX = 2230.f;
	UPROPERTY(EditAnywhere) float LidX = 2510.f;
	/** The wall's inner face: the strip curtain hangs just inside it, cans go on into the dark and are gone. */
	UPROPERTY(EditAnywhere) float ExitX = 2685.f;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Belt;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Cans;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Liquid;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Powder;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Meat;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Lids;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Grains;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Strips;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Stream;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Dust;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Head;
private:
	float T = 0.f, GrainAcc = 0.f;
	int32 LastSquirt = -1, LastPress = -1;
	struct FGrain { FVector P; float Vz, S; };
	TArray<FGrain> GrainList;
	/** Where a can S cm along its path is: up the hopper's chute for S < 0, on the belt after (eased over the lip).
	 *  Returns the location; Pitch out. */
	FVector Pose(float S, float& OutPitch) const;
};

// ============================================================================================ the mess
/** What a mess is (Dec 30: the work orders brought new ones): cow pats, alien goo, a shredded dummy's stuffing,
 *  scorch marks, a puddle from the leaky water cooler, spilt coffee. */
UENUM()
enum class ENSMessKind : uint8 { Poop, Goo, Stuffing, Scorch, Water, Coffee };

UCLASS()
class NIGHTSHIFT_API ANSPoop : public AActor
{
	GENERATED_BODY()
public:
	ANSPoop();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) bool bHasPrize = false;    // the busted Polaroid is in this one
	UPROPERTY(EditAnywhere) float Size = 1.f;
	UPROPERTY(EditAnywhere) ENSMessKind Kind = ENSMessKind::Poop;
	/** The work order it belongs to (Data/jobs/orders.json); empty = one of the opening's three by the grinder. */
	UPROPERTY(EditAnywhere) FString Job;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Pile;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Splat;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Flies;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UInstancedStaticMeshComponent> Suds;
	void Scrub(float Dt);
	bool IsClean() const { return Dirt <= 0.f; }
	float Dirt = 1.f;
private:
	float T = 0.f, Wobble = 0.f, SudsAmt = 0.f, Sparkle = -1.f, ScrubSfx = 0.f;
};

// ============================================================================================ the boss
/** A person on the floor: a hidden animated mannequin drives two CPU-skinned cartoon bodies, the disguise everyone
 *  sees and the true form only the Polaroid sees (Tools/gen_chars.py). Walks a waypoint loop with real walk/idle
 *  animation, turns smoothly, glances at the janitor. bBoss = Mr. Plimpton (the photo objective).
 *  Getting anywhere (the waypoint loop, scripted walks, going to look at something) follows a path on the navmesh
 *  round the equipment, or walks straight there if there's no path; followers steer at their spot beside the leader
 *  and slide along whatever they bump into. */
UCLASS()
class NIGHTSHIFT_API ANSSupervisor : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSSupervisor();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) TArray<FVector> Waypoints;      // world space
	UPROPERTY(EditAnywhere) FString Body = TEXT("Plimpton");
	UPROPERTY(EditAnywhere) FString Alien = TEXT("Plimpton_Alien");
	UPROPERTY(EditAnywhere) bool bBoss = true;
	UPROPERTY(EditAnywhere) float WalkSpeed = 175.f;
	UPROPERTY(EditAnywhere) float PauseMin = 2.f;
	UPROPERTY(EditAnywhere) float PauseMax = 4.f;
	UPROPERTY(EditAnywhere) FVector PauseLookAt = FVector::ZeroVector;   // face this while paused (zero = look around)
	UPROPERTY(EditAnywhere) FVector PauseFaceDir = FVector::ZeroVector;  // or face this way while paused
	UPROPERTY(EditAnywhere) float BodyScale = 1.f;
	UPROPERTY(EditAnywhere) bool bHuman = false;          // no true form: the Polaroid sees the same body
	UPROPERTY(EditAnywhere) bool bGus = false;            // the other janitor (rock-paper-scissors)
	UPROPERTY(EditAnywhere) FString DisplayName = TEXT("Mr. Plimpton");
	/** Walk behind/beside this leader at an offset in the leader's frame, instead of the waypoint loop. */
	UPROPERTY(EditAnywhere) TObjectPtr<ANSSupervisor> FollowLeader;
	UPROPERTY(EditAnywhere) FVector FollowOffset = FVector(-120, 90, 0);
	UPROPERTY(VisibleAnywhere) TObjectPtr<class UCapsuleComponent> Capsule;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class USkeletalMeshComponent> Driver;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class UNSSkin> Disguise;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class UNSSkin> TrueForm;    // only the Polaroid sees it
	UPROPERTY(VisibleAnywhere) TObjectPtr<UTextRenderComponent> Bark;

	// --- guarding (stealth jobs: ANSMission). Only cares about you inside a restricted zone.
	UPROPERTY(EditAnywhere) bool bGuard = false;
	UPROPERTY(EditAnywhere) float SightRange = 1300.f;
	UPROPERTY(EditAnywhere) float SightAngle = 48.f;      // half the width of their view, degrees
	UPROPERTY(EditAnywhere) bool bTorch = false;          // carries a flashlight (shows where they're looking)
	UPROPERTY(VisibleAnywhere) TObjectPtr<class USpotLightComponent> TorchBeam;
	/** 0 calm .. 1 caught you. */
	float Suspicion = 0.f;
	bool bSawCleaner = false; // (said their "just the cleaner" line)
	/** Something caught their eye at At (a camera flash): this much more suspicious, looking there. */
	void Notice(const FVector& At, float Amount);
	/** Forget all about it (after they've walked you out). */
	void CalmDown();

	void OnPhotographed(AActor* By);
	/** The true form only renders into the Polaroid: skin it right before a photo. */
	void PrepareForPhoto();
	void SetDisguiseVisible(bool bOn);
	/** Line everyone up for screenshots (testing). */
	void StandAt(const FVector& P, const FVector& LookAtPoint);
	/** Walk on the spot at this ground speed (cm/s), for model shots; a negative speed returns to normal. */
	void SetTreadmill(float InSpeed) { bTreadmill = InSpeed >= 0.f; TreadmillSpeed = FMath::Max(InSpeed, 0.f); }
	/** The body's total scale: the level's BodyScale times the scale its blueprint asks for. */
	float TotalScale() const { return Scale; }
	/** Standing height (cm, world) of the top of the head, without hats. */
	float HeadTop() const;

	// --- scripting (ANSScene)
	/** Walk to these points in turn, each by a path on the navmesh (bStraight: in a straight line, through anything). */
	void ScriptGo(const TArray<FVector>& Path, float InSpeed, bool bStraight = false);
	bool ScriptDone() const { return !bScripted; }
	void ScriptStop() { bScripted = false; ScriptPath.Reset(); ForgetRoute(); }
	void Hold(float Secs, const FVector& LookAtPoint) { HoldT = Secs; HoldLook = LookAtPoint; }
	void Say(const FString& Line, float Secs = 3.5f);
	/** Their voice (Data/voices.json: by name, else blueprint). */
	FString VoiceId() const;
	TWeakObjectPtr<class UAudioComponent> VoiceComp;
	void ClawGrab();
	void ClawDrop(ANSGrinder* Into);
	bool IsGrabbed() const { return bGrabbed || bFalling; }
	/** Wander over to look at something odd (a Tape Light). False if busy. */
	bool Investigate(const FVector& P);

	// --- chases (ANSChase, Dec 27): run after the janitor along the navmesh. While a chase owns them they don't do
	// their own guarding (the chase decides who sees what).
	void ChaseTo(const FVector& P, float InSpeed);
	void ChaseStop();
	bool IsChasing() const { return bChasing; }
	bool bChaseOwned = false;

	// --- INSInteractable (talk to Gus)
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
private:
	bool bScripted = false, bScriptStraight = false, bGrabbed = false, bFalling = false, bInvestigating = false;
	bool bChasing = false;
	FVector ChaseGoal = FVector::ZeroVector;
	float ChaseSpeed = 450.f;
	float BlockedT = 0.f, ExcuseT = 0.f;      // waiting on the janitor in the way, and when they last said so
	// (Dec 31) walking into something and getting nowhere: give up rather than march on the spot forever
	float StuckT = 0.f, ActualSpeed = 0.f;
	bool bFollowParked = false;
	float FollowNavT = 0.f;          // stuck following: go round by the navmesh for a while
	FVector FollowParkedAt = FVector::ZeroVector;
	void Unstick();
	FVector InvestigateAt = FVector::ZeroVector;
	TArray<FVector> ScriptPath;
	// the way to wherever they're headed: points on the navmesh (or just the goal, walking straight)
	TArray<FVector> Route;
	int32 RouteIdx = 0;
	FVector RouteGoal = FVector(FLT_MAX);
	bool bRouteStraight = false, bRouteFallback = false;
	float RouteRetry = 0.f;
	void ForgetRoute() { Route.Reset(); RouteIdx = 0; RouteGoal = FVector(FLT_MAX); }
	void PlanRoute(const FVector& Goal, bool bStraight);
	/** Head for Goal along the route (planned when the goal changes): sets the yaw and speed to walk at, true once there. */
	bool Steer(const FVector& Goal, float MaxSpeed, bool bStraight, bool bEaseIn, float Dt, float& WantYaw, float& WantSpeed);
	/** Move by Delta, sweeping a capsule against the world and sliding along what it hits (followers). */
	void MoveSwept(const FVector& Delta);
	int32 ScriptIdx = 0;
	float ScriptSpeed = 160.f, HoldT = 0.f;
	FVector HoldLook = FVector::ZeroVector, FallVel = FVector::ZeroVector;
	TWeakObjectPtr<ANSGrinder> FallInto;
	UPROPERTY() TObjectPtr<class UNSLocoAnim> Anim;
	// googly eyes: a pivot per eye on the head bone, a white ball and a pupil on it
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> EyePivots;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> EyeParts;
	TArray<FQuat> EyeRest, EyeNow;
	TArray<float> EyeWonk;
	// eyelids: a skin-coloured half shell over each eyeball that swings down to blink
	UPROPERTY() TArray<TObjectPtr<class UProceduralMeshComponent>> Lids;
	TArray<float> LidRest;
	bool bTreadmill = false;
	float TreadmillSpeed = 0.f, Scale = 1.f;
	float BlinkT = 0.f, NextBlink = 2.f, SaccadeT = 0.f;
	FVector Saccade = FVector::ZeroVector;
	void BuildEyes();
	void UpdateEyes(float Dt);
	int32 Next = 0;
	float T = 0.f, Pause = 0.f, Alert = 0.f, BarkT = 0.f, Speed = 0.f, Look = 0.f, LookP = 0.f, LookAround = 0.f, LookAroundT = 0.f;
	TWeakObjectPtr<AActor> Watch;
	FVector LastSeen = FVector::ZeroVector;
	float SinceSeen = 99.f, PathT = 0.f;
	int32 Wary = 0;                                       // 0 calm, 1 looking, 2 coming to look
	float SearchT = 0.f;                                  // (Dec 31) there and looking round: how long so far
	void TickGuard(float Dt);
public:
	/** Where their eyes are, and the way they're looking (body turned by the head). */
	FVector EyePoint() const;
	FVector GazeDir() const;
	bool IsHolding() const { return HoldT > 0.f; }
	/** Put them somewhere at once, forgetting where they were going (a tail starting over). */
	void PlaceAt(const FVector& P, float Yaw);
};

// ============================================================================================ the opening scene
UENUM()
enum class ENSSceneStep : uint8 { Idle, GusToCow, LeadCow, IntoStall, WaitWatch, WaitClaw, Grabbed, Watch, Resume, Done };

/** Directs the opening: after rock-paper-scissors Gus fetches the loose cow and leads it back to an empty stall,
 *  the claw takes Gus instead, the execs stop to watch the grinder, then carry on and send you back to work. */
UCLASS()
class NIGHTSHIFT_API ANSScene : public AActor
{
	GENERATED_BODY()
public:
	ANSScene();
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSSupervisor> Gus;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSCow> Cow;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSClaw> Claw;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSCowPens> Pens;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSGrinder> Grinder;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSSupervisor> Boss;
	UPROPERTY(EditAnywhere) int32 StallRow = 0;
	UPROPERTY(EditAnywhere) int32 StallCol = 13;
	ENSSceneStep Step = ENSSceneStep::Idle;
	void Start();          // after rock-paper-scissors
private:
	float StepT = 0.f;
	FVector Stall;
	void Go(ENSSceneStep S) { Step = S; StepT = 0.f; }
	int32 Coax = 0;
	/** Out on the plant floor (not the closet or the restroom past the +Y wall) and near enough to see Gus. */
	bool Watching(const AActor* J) const;
};

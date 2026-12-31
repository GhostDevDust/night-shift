#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NSInteract.h"
#include "NSStealth.h"
#include "NSTail.h"
#include "NSFloors.generated.h"

class ANSSupervisor;
class ANSCharacter;
class UStaticMeshComponent;
class UTextRenderComponent;
class UPointLightComponent;
class UAudioComponent;

/** The plant's other floors (Dec 30, Dustin's ask: "a manager says congratulations you've been promoted and gives you a
 *  key ring, giving you access to other floors... a bioweapon arena, maybe even clean it, and a tech area that you
 *  sneak into, that's where you find the special camera"). Everything is in Lvl_Plant, stacked: Sub-level B under the
 *  hall, Level 2 over the closet wing, joined by the freight lift between the closet and the restroom.
 *  docs/FLOORS.md has the tour. */
namespace NSFloors
{
	/** Floor heights (world Z of the walking surface). */
	constexpr float ZB = -1500.f, Z1 = 0.f, Z2 = 1080.f;
	/** Which floor a world Z is on: 0 = Sub-level B, 1 = the plant floor, 2 = Level 2. (The arena pit, 4 m under the
	 *  gallery, is still B.) */
	inline int32 Of(float Z) { return Z < -600.f ? 0 : Z > 700.f ? 2 : 1; }
	inline bool Same(float Za, float Zb) { return Of(Za) == Of(Zb); }
	/** "Sub-level B", "the plant floor", "Level 2". */
	const TCHAR* Name(int32 Floor);
}

// ============================================================================================ the freight lift
/** A freight lift you really ride (the car moves; you stand in it). Origin = the middle of the shaft at the plant
 *  floor; the car's front (+X) opens onto the hall and Sub-level B, its rear (-X) onto Level 2. A scissor gate on each
 *  end of the car, bi-parting doors (top half up, bottom half down) at each landing, three floor buttons on the car's
 *  panel and a call button beside each landing, a needle... well, a lit letter over each door. It needs a key
 *  (NeedItem: Gus's key ring); without one the key switch won't turn. People the story sends along (Ms. Hatch) ride
 *  as Riders. */
UCLASS()
class NIGHTSHIFT_API ANSLift : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSLift();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	static ANSLift* Get(const UObject* Ctx);

	/** The floors, bottom to top: key ("B", "1", "2"), what's there, the car floor's world Z, and whether that floor's
	 *  landing is on the car's rear (-X) instead of its front. */
	UPROPERTY(EditAnywhere) TArray<FString> FloorKeys;
	UPROPERTY(EditAnywhere) TArray<FString> FloorNames;
	UPROPERTY(EditAnywhere) TArray<float> FloorZ;
	UPROPERTY(EditAnywhere) TArray<bool> FloorRear;
	UPROPERTY(EditAnywhere) int32 StartFloor = 2;
	/** The car's inside (cm): depth along X, width along Y, height. */
	UPROPERTY(EditAnywhere) float CarDepth = 380.f;
	UPROPERTY(EditAnywhere) float CarWidth = 276.f;
	UPROPERTY(EditAnywhere) float CarHeight = 270.f;
	/** The landing openings, and how far out (local X) their doors are. */
	UPROPERTY(EditAnywhere) float DoorWidth = 220.f;
	UPROPERTY(EditAnywhere) float DoorHeight = 250.f;
	UPROPERTY(EditAnywhere) float LandingX = 234.f;
	/** Where the call buttons sit beside each landing door (local Y; their side of the doorway). */
	UPROPERTY(EditAnywhere) float CallY = 150.f;
	UPROPERTY(EditAnywhere) float Speed = 320.f;
	UPROPERTY(EditAnywhere) FName NeedItem = TEXT("KeyRing");

	enum class EState : uint8 { Open, Closing, Moving, Opening };
	EState State = EState::Open;
	int32 Floor = 2;          // where the car is (moving: where it left)
	int32 Target = -1;        // where it's going
	bool IsMoving() const { return State == EState::Moving; }
	bool IsOpenAt(int32 F) const { return State == EState::Open && Floor == F; }
	/** Send the car to floor F (a button). */
	void Request(int32 F);
	/** Standing in the car (feet on its floor, inside its walls). */
	bool IsInside(const AActor* A) const;
	/** Just outside the car's open side on floor F, world (where the map's X goes, where people wait). */
	FVector LandingPoint(int32 F, float Out = 130.f) const;
	/** The middle of the car's floor, world. */
	FVector CarCentre() const;
	int32 FloorIndex(const FString& Key) const;
	/** People who ride along (their feet follow the car). */
	void AddRider(ANSSupervisor* P);
	void RemoveRider(ANSSupervisor* P);
	/** Testing: put the car at floor F at once, doors open. */
	void Snap(int32 F);

	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;

private:
	UPROPERTY() TObjectPtr<USceneComponent> Car;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> CarFloor;
	UPROPERTY() TObjectPtr<UPointLightComponent> CarLamp;
	UPROPERTY() TObjectPtr<UAudioComponent> Motor;
	/** The car's two scissor gates (0 front, 1 rear): bars and lattice as instances, and an invisible blocker each. */
	UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> GateFront;
	UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> GateRear;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> GateBlock;
	UInstancedStaticMeshComponent* GateMesh(int32 G) const { return G == 0 ? GateFront.Get() : GateRear.Get(); }
	/** The car's floor buttons (index = floor), the landing call buttons (index = floor). */
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> CarButtons;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> CallButtons;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> ButtonLights;   // car buttons then call buttons: lit while that floor's wanted
	/** Each landing's two door halves (top, bottom) and its lit letter. */
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> LandTop;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> LandBottom;
	UPROPERTY() TArray<TObjectPtr<UTextRenderComponent>> Indicators;
	TArray<float> LandOpen;     // per floor 0..1
	float GateOpen[2] = { 1.f, 0.f };
	float GatePosed[2] = { -1.f, -1.f };
	float CarZ = 0.f, Vel = 0.f, StateT = 0.f, ClearT = 0.f, MotorVol = 0.f;
	bool bBuilt = false, bKeyTurned = false;
	TArray<TWeakObjectPtr<ANSSupervisor>> Riders;
	void Build();
	int32 Side(int32 F) const { return FloorRear.IsValidIndex(F) && FloorRear[F] ? 1 : 0; }
	float LocalFloorZ(int32 F) const { return FloorZ.IsValidIndex(F) ? FloorZ[F] - GetActorLocation().Z : 0.f; }
	void PoseGate(int32 G, float Open);
	void PoseLanding(int32 F, float Open);
	/** Someone standing in the doorway of the open side (the gate would close on them). */
	bool DoorwayBlocked() const;
	bool HasKey(const ANSCharacter* By) const;
	int32 ButtonFloor(const UPrimitiveComponent* C, bool& bCall) const;
	void KeepPlayerAboard(float OldZ);
};

// ============================================================================================ the promotion
/** Directs "you've been promoted" (Dustin's words). Once Gus is gone and the opening's three messes are mopped, a
 *  little later the freight lift comes down, Ms. Hatch (Facilities) walks out and over to you, makes it official and
 *  hands you Gus's key ring (keychain flashlight included); your first work order goes to the laptop; she rides back
 *  up to her office on Level 2. Her lines are the conversation Convo (Data/quests/promotion.json, "direct"). */
UCLASS()
class NIGHTSHIFT_API ANSPromotion : public AActor
{
	GENERATED_BODY()
public:
	ANSPromotion();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) FString Manager = TEXT("Hatch");
	UPROPERTY(EditAnywhere) TObjectPtr<ANSLift> Lift;
	UPROPERTY(EditAnywhere) FString Convo = TEXT("promotion");
	/** The line (index into the conversation) she hands the keys over on. */
	UPROPERTY(EditAnywhere) int32 KeysAtLine = 1;
	UPROPERTY(EditAnywhere) FString Order = TEXT("arena");
	/** Seconds after the messes are done before she comes ("a little later"). */
	UPROPERTY(EditAnywhere) float Delay = 6.f;
	/** Her way back to the office on Level 2 (world, walked in turn once she's off the lift), and where she faces there. */
	UPROPERTY(EditAnywhere) TArray<FVector> OfficePath;
	UPROPERTY(EditAnywhere) FVector OfficeLook = FVector::ZeroVector;

	enum class EStep : uint8 { Idle, Wait, Summon, RideDown, Exit, Approach, Talk, Leave, Board, RideUp, ToOffice, Done };
	EStep Step = EStep::Idle;
	/** Start now (testing: ns.Promote). */
	void Begin();
	void Replay();
	/** Skip to the end: keys given, order out, her back in her office. */
	void Finish();
private:
	TWeakObjectPtr<ANSSupervisor> Hatch;
	float StepT = 0.f, ReplanT = 0.f, NagT = 0.f;
	bool bKeys = false;
	/** The key ring in the air: tossed from her hand to yours. */
	TWeakObjectPtr<AActor> Toss;
	float TossT = -1.f;
	FVector TossFrom = FVector::ZeroVector;
	FVector Home = FVector::ZeroVector; float HomeYaw = 0.f;
	TArray<FVector> SavedWaypoints;
	void Go(EStep S);
	ANSSupervisor* FindHatch();
	/** Hand Gus's keys over (bToss: she tosses them and you catch them; else straight into your pocket). */
	void GiveKeys(bool bToss = false);
	void TickToss(float Dt);
};

// ============================================================================================ the specimen
/** Specimen H-7, "the Hound": a bioweapon bred from the plant's cattle (to hunt the people the broadcast can't reach,
 *  down in the sewers). A hunched horned brute built from parts like the cows (SM_Spec*): paces its holding pen behind
 *  the gate, watches you, throws itself at the bars if you come close, and in a trial comes out after the dummy.
 *  Moves on its own floor in straight lines (the arena pit is open ground). Tagged photo:specimen. */
UCLASS()
class NIGHTSHIFT_API ANSSpecimen : public AActor
{
	GENERATED_BODY()
public:
	ANSSpecimen();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> BodyPivot;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Head;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Jaw;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Tail;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LegFL;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LegFR;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LegBL;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> LegBR;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UTextRenderComponent> TagText;

	/** It paces between these in its pen (world, on its floor). */
	UPROPERTY(EditAnywhere) FVector PenA = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) FVector PenB = FVector::ZeroVector;
	/** Just inside the gate (where it slams into the bars), and the arena side of it (come this close and it does). */
	UPROPERTY(EditAnywhere) FVector GateIn = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) FVector GateOut = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) float Scale = 1.f;

	enum class EMode : uint8 { Pen, Lunge, Script, Maul, Sniff, Charge, Stunned };
	EMode Mode = EMode::Pen;
	/** Scripted: go there (run or walk), then stand. */
	void GoTo(const FVector& P, float InSpeed);
	bool Arrived() const { return Mode == EMode::Script && bArrived; }
	void Maul(float Secs) { Mode = EMode::Maul; ModeT = Secs; }
	void Sniff(float Secs) { Mode = EMode::Sniff; ModeT = Secs; }
	void Charge(AActor* Who) { Mode = EMode::Charge; Prey = Who; }
	void BackToPen() { Mode = EMode::Pen; PaceT = 0.f; }
	void Roar();
	void LookAt(const FVector& P) { LookPoint = P; LookT = 2.f; }
	/** The arena's gate is shut (it can't get past GateIn). */
	bool bGateShut = true;
	/** Called when it hits the bars (the arena shakes the gate). */
	TFunction<void()> OnSlam;
	float ModeT = 0.f;
private:
	float T = 0.f, WalkT = 0.f, WalkAmt = 0.f, Speed = 0.f, WantSpeed = 0.f, PaceT = 0.f, LungeCool = 4.f, GrowlT = 6.f;
	float JawOpen = 0.f, JawWant = 0.f, RoarT = 0.f, LookT = 0.f, HeadYaw = 0.f, HeadPitch = 0.f, BodyPitch = 0.f;
	FVector Goal = FVector::ZeroVector, LookPoint = FVector::ZeroVector;
	bool bArrived = false, bPaceB = false, bSlammed = false;
	TWeakObjectPtr<AActor> Prey;
	/** Head toward Goal at up to MaxSpeed; true there. */
	bool Steer(float Dt, float MaxSpeed);
	void PoseLegs(float Swing);
};

// ============================================================================================ the arena
/** Arena 1, Sub-level B. Directs the work order "arena" (Data/jobs/orders.json: the post-trial mess, ANSPoop Job =
 *  "arena") and what comes after it: the PA thanks you and gives you thirty seconds to clear the arena, then the next
 *  trial: the buzzer, the red beacon, the gate goes up, a dummy dressed as a sewer worker comes down on its cable and
 *  the Hound goes for it (or for you, if you're still down there: the handlers haul you out). It shreds the dummy,
 *  sniffs at the big drain in the floor, and is sent back to its pen. Watch it from the gallery window. */
UCLASS()
class NIGHTSHIFT_API ANSArena : public AActor
{
	GENERATED_BODY()
public:
	ANSArena();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) TObjectPtr<ANSSpecimen> Specimen;
	UPROPERTY(EditAnywhere) FString Order = TEXT("arena");
	/** The pit (a box: centre and half size): down here when the gate opens = in trouble. */
	UPROPERTY(EditAnywhere) FVector PitCentre = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) FVector PitExtent = FVector(1000.f, 700.f, 300.f);
	/** Where the handlers put you after hauling you out (the gallery), and the way you face. */
	UPROPERTY(EditAnywhere) FVector Gallery = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) float GalleryYaw = -90.f;
	/** The gate (world: bottom middle of the opening; it lifts), its width; the winch over the pit (world floor point
	 *  under it) and the big drain. */
	UPROPERTY(EditAnywhere) FVector GateAt = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) float GateYaw = 0.f;
	UPROPERTY(EditAnywhere) FVector WinchAt = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) float WinchHeight = 1150.f;
	UPROPERTY(EditAnywhere) FVector DrainAt = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) float Countdown = 30.f;
	/** Lights with this tag come on red while a trial runs. */
	UPROPERTY(EditAnywhere) FName BeaconTag = TEXT("ArenaBeacon");

	enum class EState : uint8 { Waiting, Countdown, Trial, After };
	EState State = EState::Waiting;
	/** Testing: start the countdown (or straight into the trial). */
	void StartCountdown(float Secs = -1.f);
	bool InPit(const AActor* A) const;
private:
	UPROPERTY() TObjectPtr<USceneComponent> GateRoot;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Gate;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> GateBlock;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Cable;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Dummy;
	TArray<TWeakObjectPtr<class ULightComponent>> Beacons;
	float StateT = 0.f, GateOpen = 0.f, GateShake = 0.f, DummyDrop = 0.f, LastTick = 0.f, HauledT = -1.f, PaT = 0.f;
	int32 Beat = 0;
	bool bDummyDown = false, bDummyOff = false;
	FVector DummyVel = FVector::ZeroVector, DummyPos = FVector::ZeroVector;
	void SetState(EState S);
	void PA(const FString& Line, float Secs = 4.f, bool bChime = true);
	void TickTrial(float Dt, ANSCharacter* J);
	void HaulOut(ANSCharacter* J);
	void Shred();
	void PoseGate();
	void PoseDummy();
};

// ============================================================================================ things to read
/** Something with writing on it you can stop and read (a whiteboard, a file, a screen, graffiti in a stall): E brings
 *  it up on screen (UNSStory::Read), E again or walking off puts it down. Reading it can teach quest cards whose learn
 *  is {"read": ClueId}. No collision of its own: the crosshair finds it by distance and facing (ANSProxSpot). */
UCLASS()
class NIGHTSHIFT_API ANSClue : public ANSProxSpot
{
	GENERATED_BODY()
public:
	ANSClue();
	UPROPERTY(EditAnywhere) FString ClueId;
	UPROPERTY(EditAnywhere) FString Title;
	UPROPERTY(EditAnywhere) FString Body;
	UPROPERTY(EditAnywhere) FString Prompt = TEXT("Read it");
	/** Needs this much light? No: but in the dark (bDark) you can't make it out without the flashlight. */
	UPROPERTY(EditAnywhere) bool bDark = false;
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
};

// ============================================================================================ security upstairs
/** The plant's own security (Level 2's Signal & Imaging wing): restricted zones and guards like the bank job, but no
 *  job around them: the story's objective stays up, being caught walks you back out to Checkpoint (and takes back
 *  the camera if you're still in the wing with it: it goes back in the reject bin), and there's no end card. */
UCLASS()
class NIGHTSHIFT_API ANSPlantWatch : public ANSMission
{
	GENERATED_BODY()
public:
	ANSPlantWatch();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	virtual FString Objective() const override { return FString(); }
	virtual bool MapTarget(const FVector& From, FVector& Out) const override { return false; }
	virtual bool OwnsMap() const override { return false; }
	virtual void OnBossPhoto() override {}
	/** Where the camera goes back to if they take it off you (the reject bin), world. */
	UPROPERTY(EditAnywhere) FVector CameraHome = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) FString WalkedOut = TEXT("Officer Kemp walks you back to the lift. \"Custodial doesn't come in here. Ever.\"");
protected:
	virtual void StartJob() override {}
	virtual void SetStep(ENSMissionStep S) override { Step = S; }
	virtual void SendBack() override;
	virtual const TCHAR* CaughtLine() const override;
private:
	bool bCameraOut = false;
	float OutT = 0.f;
};

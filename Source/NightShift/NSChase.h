#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NSChase.generated.h"

class ANSSupervisor;
class ANSCharacter;
class ANSHideCloset;

/** What kind of moment it is.
 *  Chase: they know where you are and come running. Lose them (break their line of sight, then hide in a locker or a
 *    duct where they didn't see you get in) or get to a safe point.
 *  Hide: footsteps, a countdown ("HIDE!"), then they walk in and look round the room (the Sweep). Seen: it's a chase.
 *  Hunt: a lockdown. They sweep the place looking for you until you get out (a safe point); seen, they chase; lost,
 *    they go back to sweeping. */
UENUM()
enum class ENSChaseKind : uint8 { Chase, Hide, Hunt };

/** A chase (Dec 27, Dustin's ask: "a few times where the aliens are chasing you or you're running to a hiding spot").
 *  Placed by the level builders, started by the story (ANSChase::Start(this, "plimpton")) or by walking into its
 *  trigger box. It runs the people in Chasers (ANSSupervisor::ChaseTo): they run along the navmesh to where they last
 *  saw you; within CatchDist, you're caught: a fade, and the chase starts over from Retry. The red X on the map
 *  points at the nearest place to hide (or the way out). docs/CHASES.md. */
UCLASS()
class NIGHTSHIFT_API ANSChase : public AActor
{
	GENERATED_BODY()
public:
	ANSChase();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	/** The chase with this id in the level (nullptr if none). */
	static ANSChase* Find(const UObject* Ctx, const FString& Id);
	/** Start the chase with this id (true if there is one and it wasn't already done). */
	static bool Start(const UObject* Ctx, const FString& Id);
	/** The one running now, if any. */
	static ANSChase* Running(const UObject* Ctx);

	UPROPERTY(EditAnywhere) FString Id;
	UPROPERTY(EditAnywhere) ENSChaseKind Kind = ENSChaseKind::Chase;
	/** Who comes after you: people by display name or blueprint (Body). */
	UPROPERTY(EditAnywhere) TArray<FString> Chasers;
	UPROPERTY(EditAnywhere) float RunSpeed = 470.f;          // the janitor walks 360, sprints 660
	UPROPERTY(EditAnywhere) float CatchDist = 115.f;
	/** How far they see you while chasing (no cone: they're looking for you), and when sweeping (in their cone). */
	UPROPERTY(EditAnywhere) float SightRange = 2400.f;
	UPROPERTY(EditAnywhere) float SweepSight = 1300.f;
	/** Out of their sight this long (and far enough off) and you've outrun them. */
	UPROPERTY(EditAnywhere) float LoseSecs = 7.f;
	/** Lost you: how long they look round where they last saw you. */
	UPROPERTY(EditAnywhere) float SearchSecs = 6.f;
	/** Hide: seconds of warning before they come in. */
	UPROPERTY(EditAnywhere) float Countdown = 8.f;
	/** Hide / Hunt: the points they walk and look round at (each starts at a different one). */
	UPROPERTY(EditAnywhere) TArray<FVector> Sweep;
	UPROPERTY(EditAnywhere) float SweepSpeed = 190.f;
	UPROPERTY(EditAnywhere) float SweepLook = 2.5f;           // seconds at each point
	/** Reaching one of these (and staying SafeHold seconds: lifting a lid) ends it: you got away. */
	UPROPERTY(EditAnywhere) TArray<FVector> SafePoints;
	UPROPERTY(EditAnywhere) float SafeRadius = 150.f;
	UPROPERTY(EditAnywhere) float SafeHold = 0.f;
	UPROPERTY(EditAnywhere) FString SafeLabel = TEXT("Lifting the lid...");
	/** Lockers and ducts count as hiding places (if nobody sees you get in). */
	UPROPERTY(EditAnywhere) bool bLockersHide = true;
	/** Caught: you start over here (zero: wherever you were when it began). */
	UPROPERTY(EditAnywhere) FVector Retry = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) float RetryYaw = 0.f;
	/** Walking into this box (centre, half size) starts it, once (zero extent: no trigger). */
	UPROPERTY(EditAnywhere) FVector TriggerAt = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) FVector TriggerExtent = FVector::ZeroVector;
	/** ...and only while the job (ANSMission) is at this step or later (0 any). */
	UPROPERTY(EditAnywhere) int32 TriggerStep = 0;
	// --- what they say, and what the HUD says
	UPROPERTY(EditAnywhere) FString StartWho;                 // shouts the StartLine as it begins (a person, maybe not a chaser)
	UPROPERTY(EditAnywhere) FString StartLine;
	UPROPERTY(EditAnywhere) FString StartToast = TEXT("RUN!");
	UPROPERTY(EditAnywhere) FString Objective = TEXT("RUN! Break their line of sight, then hide");
	UPROPERTY(EditAnywhere) FString SweepLines;               // '|' separated: muttered while sweeping
	UPROPERTY(EditAnywhere) FString ShoutLines;               // '|' separated: shouted running after you (empty: the usual)
	UPROPERTY(EditAnywhere) FString DoneToast = TEXT("...they're gone. You lost them.");
	UPROPERTY(EditAnywhere) FString CaughtText = TEXT("CAUGHT");
	/** The alarm (S_Alarm, looping) and red lights while it runs (Hunt). */
	UPROPERTY(EditAnywhere) bool bAlarm = false;
	/** Lights with this actor tag come on (and spin) while the alarm's going. */
	UPROPERTY(EditAnywhere) FName AlarmLightTag = TEXT("AlarmLight");

	enum class EState : uint8 { Idle, Countdown, Sweep, Chasing, Searching, Busted, Caught, Done };
	EState State = EState::Idle;
	int32 TimesCaught = 0;
	bool bGotAway = false;                // ended at a safe point (not by losing them)

	void Begin();
	/** Over: let everyone go back to what they were doing. bSafe: you reached a safe point. */
	void Finish(bool bSafe, bool bQuiet = false);
	bool IsRunning() const { return State != EState::Idle && State != EState::Done; }
	bool IsDone() const { return State == EState::Done; }
	/** Where the red X goes: the nearest place to hide that they aren't nearer to, or the way out. */
	bool MapTarget(const FVector& From, FVector& Out) const;
	FString ObjectiveText() const;
	/** 0..1: how close the nearest of them is (the eye meter, the music). */
	float Heat = 0.f;
	/** Testing: log the state. */
	FString Describe() const;

private:
	struct FRunner
	{
		TWeakObjectPtr<ANSSupervisor> P;
		FVector Home = FVector::ZeroVector; float HomeYaw = 0.f;
		int32 SweepIdx = 0, Swept = 0;
		float HoldT = 0.f, SeenT = 99.f, SayT = 0.f;
		bool bWalking = false;
	};
	TArray<FRunner> Runners;
	float StateT = 0.f, CaughtT = -1.f, SinceSeen = 99.f, SinceSeenOpen = 99.f, Grace = 0.f, SafeT = 0.f, ReplanT = 0.f;
	FVector LastKnown = FVector::ZeroVector, RetryAt = FVector::ZeroVector;
	float RetryAtYaw = 0.f;
	bool bTriggered = false, bOwnBlack = false, bPrevHidden = false;
	TWeakObjectPtr<ANSHideCloset> BustedLocker;
	TWeakObjectPtr<ANSSupervisor> Buster;
	UPROPERTY() TObjectPtr<class UAudioComponent> AlarmSound;
	TArray<TWeakObjectPtr<class ULightComponent>> AlarmLights;

	void Gather();
	void SetState(EState S);
	bool Sees(const ANSSupervisor* G, const ANSCharacter* J, bool bCone) const;
	void TickRunners(float Dt, ANSCharacter* J);
	void StartSweeping();
	void SayFrom(ANSSupervisor* P, const FString& Lines, float Secs = 2.5f);
	void Caught(ANSSupervisor* By);
	void Reset();
	void SetAlarm(bool bOn);
};

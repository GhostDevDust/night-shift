#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NSInteract.h"
#include "NSStealth.h"
#include "NSTail.generated.h"

class ANSCharacter;
class ANSSupervisor;
class UStaticMeshComponent;

/** Something you use by walking up to it and looking its way (a phone booth, a bench, a ladder): the janitor's
 *  crosshair finds it by distance and facing, so it needs no collision of its own. */
UCLASS(Abstract)
class NIGHTSHIFT_API ANSProxSpot : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSProxSpot();
	/** How close you have to be (cm, flat) to the focus point. */
	UPROPERTY(EditAnywhere) float Reach = 170.f;
	/** Actor-local point you look toward to use it. */
	UPROPERTY(EditAnywhere) FVector FocusAt = FVector(0, 0, 100);
	/** > 0 when it wants the crosshair (bigger is better). */
	virtual float FocusScore(const ANSCharacter* By, const FVector& Eye, const FVector& Dir) const;
	virtual FText GetPrompt(ANSCharacter* By) const override { return FText::GetEmpty(); }
	virtual void Interact(ANSCharacter* By) override {}
protected:
	float ScoreAt(const FVector& P, const FVector& Eye, const FVector& Dir, const ANSCharacter* By) const;
};

/** A place to blend in while you tail someone: you stop and do something ordinary (pretend to make a call, sit and
 *  read the paper, look in a shop window) and look around as much as you like. Whoever you're following barely
 *  notices you while you're at one. E to use, E again to stop. +X is the way you face while you're there. */
UCLASS()
class NIGHTSHIFT_API ANSBlendSpot : public ANSProxSpot
{
	GENERATED_BODY()
public:
	ANSBlendSpot();
	UPROPERTY(EditAnywhere) FString Prompt = TEXT("Pretend to make a call");
	UPROPERTY(EditAnywhere) FString Doing = TEXT("On the phone");
	/** Actor-local: where you stand (or sit) while you're at it, and where you step off to afterwards. */
	UPROPERTY(EditAnywhere) FVector Stand = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) FVector LeaveAt = FVector(90, 0, 0);
	/** Sitting: the eye comes down this far. */
	UPROPERTY(EditAnywhere) float EyeDrop = 0.f;
	UPROPERTY(EditAnywhere) float LookPitch = 0.f;
	/** How much of you still gets noticed here (0 = nothing, 1 = like standing in the open). */
	UPROPERTY(EditAnywhere) float Cover = 0.1f;

	FVector StandPoint() const;
	FVector LeavePoint() const;
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
};

/** A ladder between the sewer and the street (a manhole up top). E at either end climbs: a short fade, and you're
 *  at the other end. The actor sits at the ladder's foot; Top is where you come out up on the street. */
UCLASS()
class NIGHTSHIFT_API ANSLadder : public ANSProxSpot
{
	GENERATED_BODY()
public:
	ANSLadder();
	virtual void Tick(float Dt) override;
	/** World: up top, the floor point beside the manhole you come out at, and the way you face. */
	UPROPERTY(EditAnywhere) FVector Top = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) float TopYaw = 0.f;
	/** World: the manhole itself, what you look at up top to climb down (zero = Top). */
	UPROPERTY(EditAnywhere) FVector Hole = FVector::ZeroVector;
	/** The way you face at the foot. */
	UPROPERTY(EditAnywhere) float BottomYaw = 0.f;
	/** Down here, this is where you arrive (world; zero = the actor). Lets two manholes share one sewer. */
	UPROPERTY(EditAnywhere) FVector Bottom = FVector::ZeroVector;
	UPROPERTY(EditAnywhere) bool bNoBottom = false;          // only the manhole end can be used (it comes down elsewhere)
	UPROPERTY(EditAnywhere) bool bLockedUntilEscape = false;  // rusted shut until the job's done
	UPROPERTY(EditAnywhere) FString UpPrompt = TEXT("Climb up to the street");
	UPROPERTY(EditAnywhere) FString DownPrompt = TEXT("Climb down the manhole");

	virtual float FocusScore(const ANSCharacter* By, const FVector& Eye, const FVector& Dir) const override;
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
	/** Climb now (testing): up or down. */
	void Climb(ANSCharacter* By, bool bUp);
	FVector FootPoint() const { return Bottom.IsNearlyZero() ? GetActorLocation() : Bottom; }
	bool IsUp(const ANSCharacter* By) const;
private:
	float ClimbT = -1.f;
	bool bGoingUp = true, bMoved = false;
	TWeakObjectPtr<ANSCharacter> Climber;
};

/** One step of the route: walk somewhere, stop, look back, talk. Read from Data/jobs/<Script>.json. */
struct FNSTailBeat
{
	struct FLine { FString Who, Say; };
	struct FOther { FString Who; TArray<FVector> Go; float Speed = 110.f; FVector Face = FVector::ZeroVector; };
	FString Id;
	TArray<FVector> Go;            // walk these points in turn
	float Speed = 110.f;
	FVector Face = FVector::ZeroVector;   // turn to face this once there (zero: keep facing)
	float Check = 0.f;             // then look back for this long (seconds)
	FVector Look = FVector::ZeroVector;   // ...at this point (zero: back the way he came)
	bool bMirror = false;          // while holding he watches you in a shop window's reflection
	float WaitNear = 0.f;          // don't go on until you're this close (and up on the street)
	TArray<FLine> Lines;
	float Hold = 0.f;              // stand a while after the lines
	FString Card;                  // a quest card you learn by hearing the lines
	FString TagWho, Tag;           // an actor tag for the beat's length (a photo a quest card wants)
	bool bKeepTag = false;         // ...or until the job's over
	bool bStakeout = false;        // from here on: the stakeout (no losing him; get the photos)
	bool bLoop = false;            // play the lines again and again (with Hold between)
	float CheckEvery = 0.f;        // looping: look Look's way every so often
	bool bHasStart = false, bHasCp = false;
	FVector Start = FVector::ZeroVector; float StartYaw = 0.f;    // he starts this beat over from here
	FVector Cp = FVector::ZeroVector; float CpYaw = 0.f;          // ...and you from here
	TArray<FOther> Others;         // what everyone else does when the beat starts
};

/** Night three: tail someone down the street without being noticed and get the evidence on film (a PI job).
 *  The person you follow (Target, by blueprint) walks a scripted route (Data/jobs/tail.json): he stops, checks
 *  behind him, talks, crosses the street. If he looks back and sees you in the open (worse moving, worse close up,
 *  barely at all while you're blending in at a phone booth or a bench) his suspicion fills; full, he's made you.
 *  Fall too far behind or out of sight too long and you've lost him. Either way the beat starts over. At the end
 *  is a stakeout: guards (ANSSupervisor bGuard, the job's Restricted zone) and the photos the case file wants
 *  (quest cards with photo tags). Then back down a manhole. */
UCLASS()
class NIGHTSHIFT_API ANSTailJob : public ANSMission
{
	GENERATED_BODY()
public:
	ANSTailJob();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	static ANSTailJob* GetTail(const UObject* Ctx);

	UPROPERTY(EditAnywhere) FString Script = TEXT("tail");
	UPROPERTY(EditAnywhere) FString Target = TEXT("Anchor");
	UPROPERTY(EditAnywhere) FString TargetName = TEXT("Chet Sterling");

	// --- the rules (the script can override them)
	float SightRange = 2600.f, SightAngle = 55.f;    // looking back
	float Close = 600.f;                             // closer than this and he notices you twice as fast
	float LoseDist = 4200.f, LoseSecs = 14.f;
	float Hear = 1700.f;                             // close enough to make out what he says

	TArray<FNSTailBeat> Beats;
	TArray<FString> Evidence;        // quest cards the case file needs
	TArray<FString> EvidenceText;
	FString Briefing;                // the Underground contact

	// state
	int32 Beat = 0;
	float Suspicion = 0.f;
	int32 TimesMade = 0, TimesLost = 0;
	bool bOnStreet = false, bStakeout = false;
	bool IsLookingBack() const { return (Stage == EBeatStage::Checking && StageT < CheckTurnAt) || LoopCheckT > 0.f || IsMirror(); }
	bool IsMirror() const { return Stage == EBeatStage::Holding && Beats.IsValidIndex(Beat) && Beats[Beat].bMirror; }
	bool HasEvidence() const;
	/** Testing (ns.Follow): walk the janitor along behind him at about this distance, standing still whenever he
	 *  looks back; in the stakeout, wait at the end of the alley. 0 = off. */
	float AutoFollow = 0.f;
	/** Testing: start the route from this beat (index or id). */
	void JumpTo(int32 B);
	int32 FindBeat(const FString& Id) const;

	virtual FString Objective() const override;
	virtual void OnFlash(const FVector& At, const ANSCharacter* By) override;
	virtual void OnBossPhoto() override {}
	virtual void OnChaseDone(class ANSChase* C, bool bSafe) override;
	virtual bool MapTarget(const FVector& From, FVector& Out) const override;
protected:
	virtual void StartJob() override;
	virtual void SetStep(ENSMissionStep S) override;
	virtual void SendBack() override;
	virtual const TCHAR* CaughtLine() const override;
private:
	enum class EBeatStage : uint8 { Start, Walking, Facing, Checking, Talking, Holding, Waiting, Next };
	EBeatStage Stage = EBeatStage::Start;
	float StageT = 0.f, LineT = 0.f, NextCheckT = 0.f, LoopCheckT = 0.f, CheckTurnAt = 0.f, SinceSeenT = 0.f, OutOfSightT = 0.f, BarkT = 0.f;
	int32 LineIdx = -1, LinesHeard = 0;
	bool bLoaded = false;
	TWeakObjectPtr<ANSSupervisor> Tgt;               // the target
	TMap<FString, TWeakObjectPtr<ANSSupervisor>> People;
	TArray<TPair<TWeakObjectPtr<AActor>, FName>> TagsOn;
	FVector CameFrom = FVector::ZeroVector;
	// failing a beat: fade out, start over, fade in
	float FailT = -1.f;
	FString FailWhy;
	FVector StakeoutCp = FVector::ZeroVector; float StakeoutCpYaw = 0.f;
	int32 Wary = 0;
	float GraceT = 0.f;            // just started over: no losing him for a moment
	void Load();
	ANSSupervisor* Person(const FString& Body);
	void StartBeat(int32 B);
	void TickBeat(float Dt);
	void SayLine(const FNSTailBeat::FLine& L);
	void TickWatch(float Dt, ANSCharacter* J);
	float Visibility(ANSCharacter* J, bool& bLooking) const;
	void Fail(const FString& Why);
	void Restart();
	int32 RestartBeat() const;
	void ClearTags(bool bAll);
	void UpdateHud(ANSCharacter* J);
	void TickAutoFollow(float Dt, ANSCharacter* J);
	float AutoPathT = 0.f;
	TArray<FVector> AutoPath;
};

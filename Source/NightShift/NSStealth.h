#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NSInteract.h"
#include "NSStealth.generated.h"

class ANSCharacter;
class ANSSupervisor;
class UStaticMeshComponent;
class UTextRenderComponent;

/** What a zone means for the janitor. Restricted: guards who see you there get suspicious. Duct: you're inside the
 *  walls, nobody can see you. */
UENUM()
enum class ENSZoneKind : uint8 { Restricted, Duct };

/** A box of space (actor transform + Extent, no collision). Placed by the level builder. */
UCLASS()
class NIGHTSHIFT_API ANSZone : public AActor
{
	GENERATED_BODY()
public:
	ANSZone();
	UPROPERTY(EditAnywhere) ENSZoneKind Kind = ENSZoneKind::Restricted;
	UPROPERTY(EditAnywhere) FVector Extent = FVector(200.f);   // half size, cm
	bool Contains(const FVector& P) const;
};

/** A tall janitor's locker with a louvered door: E to step inside and pull the door to (you look out through the
 *  slats and nobody can see you), E again to step out. +X is the way the door faces; origin on the floor. */
UCLASS()
class NIGHTSHIFT_API ANSHideCloset : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSHideCloset();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) float Width = 110.f;
	UPROPERTY(EditAnywhere) float Depth = 95.f;
	UPROPERTY(EditAnywhere) float Height = 225.f;
	UPROPERTY(EditAnywhere) FLinearColor Color = FLinearColor(0.32f, 0.42f, 0.5f);
	UPROPERTY(EditAnywhere) FString Label = TEXT("JANITORIAL");
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Hinge;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> DoorBlock;   // invisible: the closed door's collision
	UPROPERTY(VisibleAnywhere) TObjectPtr<UTextRenderComponent> Sign;

	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
	void Enter(ANSCharacter* By);
	void Leave(ANSCharacter* By);
	bool IsOccupied() const { return bInside; }
	FVector InsidePoint() const;
	FVector OutsidePoint() const;
private:
	bool bInside = false, bBuilt = false;
	float Open = 0.f, OpenT = 0.f;
	void Build();
};

/** A grille in a wall opening at floor level: the way into the ducts. E opens it (it swings up and stays open);
 *  crouch (C) to crawl through. As a window (bWindow) it's a fixed grille in a duct's side you can look and take
 *  photos through, but not climb through. +X faces out of the wall; origin = bottom middle of the opening. */
UCLASS()
class NIGHTSHIFT_API ANSDuctVent : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSDuctVent();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) float Width = 80.f;
	UPROPERTY(EditAnywhere) float Height = 75.f;
	UPROPERTY(EditAnywhere) bool bWindow = false;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Hinge;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Blocker;    // stops you, not looks or photos

	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
	bool IsOpen() const { return bOpen; }
private:
	bool bOpen = false, bBuilt = false;
	float Swing = 0.f;
	void Build();
};

enum class ENSMissionStep : uint8 { Briefing, GetIn, Escape, Done };

/** Directs a stealth job (the bank): the objective, what the HUD's eye meter shows, being caught (fade out, walked
 *  back to the checkpoint, the photo taken off you), the boss photo, getting back out, the end card.
 *  Guards are ANSSupervisors with bGuard: they only care about you inside Restricted zones, and never see you in a
 *  duct or a locker. */
UCLASS()
class NIGHTSHIFT_API ANSMission : public AActor
{
	GENERATED_BODY()
public:
	ANSMission();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	static ANSMission* Get(const UObject* Ctx);

	UPROPERTY(EditAnywhere) FString Title = TEXT("THE BANK JOB");
	UPROPERTY(EditAnywhere) FString Contact = TEXT("bankjob");     // the Underground's briefing (Data/quests)
	UPROPERTY(EditAnywhere) FString BossName = TEXT("the Chairman");
	UPROPERTY(EditAnywhere) FVector Checkpoint = FVector::ZeroVector;   // where you're walked back to, and the way out
	UPROPERTY(EditAnywhere) float CheckpointYaw = 0.f;
	UPROPERTY(EditAnywhere) float ExitRadius = 220.f;
	/** Once the end card has been up a while, on to the next night (empty: stay). */
	UPROPERTY(EditAnywhere) FString NextMap;
	/** The chase (ANSChase id) that starts when you've got what you came for (empty: none): the bank's lockdown. */
	UPROPERTY(EditAnywhere) FString EscapeChase;
	/** Other ways out (world, floor): a drain the Underground pull you down (the red X on the map points at the nearest). */
	UPROPERTY(EditAnywhere) TArray<FVector> ExtraExits;

	ENSMissionStep Step = ENSMissionStep::Briefing;
	int32 TimesCaught = 0;
	float Elapsed = 0.f;
	bool bGuardsBlind = false;     // testing: nobody sees anything

	bool IsTrespassing(const FVector& P) const;
	bool IsInDuct(const FVector& P) const;
	/** Guards look for this: in a restricted zone, not in a locker or a duct. */
	bool CanBeSeen(const ANSCharacter* J) const;
	virtual void Caught(ANSSupervisor* By);
	/** The Polaroid went off at At: anyone who sees the flash gets very suspicious (unless you're out of sight). */
	virtual void OnFlash(const FVector& At, const ANSCharacter* By);
	virtual void OnBossPhoto();
	virtual FString Objective() const;
	/** Where the red X goes on the map (false: nowhere in particular). */
	virtual bool MapTarget(const FVector& From, FVector& Out) const;
	/** The map's red X is this job's to say (false: the story's, like night one; the plant's security). */
	virtual bool OwnsMap() const { return true; }
	/** A chase (ANSChase) is over: bSafe = you got to one of its safe points. */
	virtual void OnChaseDone(class ANSChase* C, bool bSafe);
	bool HasPhoto() const { return bHavePhoto; }
	bool IsCaughtNow() const { return CaughtT >= 0.f; }
protected:
	TArray<TWeakObjectPtr<ANSZone>> Zones;
	float CaughtT = -1.f, NoticeT = 0.f, DoneT = 0.f;
	bool bAimed = false, bLeft = false, bOwnBlack = false;
	TWeakObjectPtr<ANSSupervisor> CaughtBy;
	bool bHavePhoto = false;
	int32 JobPhoto = -1; // (the photo of the boss, so being caught can take it)
	/** A fresh start of this job (not carried on from an earlier visit): set up the tools and say where you are. */
	virtual void StartJob();
	virtual void SetStep(ENSMissionStep S);
	/** Caught: put the janitor back (the fade is at its darkest). */
	virtual void SendBack();
	/** Lines a guard shouts when he catches you. */
	virtual const TCHAR* CaughtLine() const;
};

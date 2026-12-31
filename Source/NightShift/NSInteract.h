#pragma once
#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "GameFramework/Actor.h"
#include "NSInteract.generated.h"

class ANSCharacter;
class UStaticMeshComponent;

UINTERFACE(MinimalAPI)
class UNSInteractable : public UInterface { GENERATED_BODY() };

/** Anything the janitor can press E on. */
class INSInteractable
{
	GENERATED_BODY()
public:
	virtual FText GetPrompt(ANSCharacter* By) const = 0;
	virtual bool CanInteract(ANSCharacter* By) const { return true; }
	virtual void Interact(ANSCharacter* By) = 0;
};

/** A thing you pick up: adds Item to the inventory and disappears. Bobs and glints so it reads as a pickup. */
UCLASS()
class NIGHTSHIFT_API ANSPickup : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSPickup();
	UPROPERTY(EditAnywhere) FName Item = TEXT("DuctTape");
	UPROPERTY(EditAnywhere) FName MeshName = NAME_None;     // generated mesh (SM_...), or none for a coloured shape
	UPROPERTY(EditAnywhere) FLinearColor Color = FLinearColor(.8f, .8f, .8f);
	UPROPERTY(EditAnywhere) FVector ShapeScale = FVector(.2f);
	UPROPERTY(EditAnywhere) bool bBob = false;
	UPROPERTY(EditAnywhere) int32 Count = 1;
	UPROPERTY(EditAnywhere) FVector MeshScale = FVector(1.f);
	/** Tumble to the floor first (dropped out of something). */
	bool bFall = false;
	FVector FallVel = FVector::ZeroVector;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Mesh;

	virtual void OnConstruction(const FTransform& T) override;
	virtual void Tick(float Dt) override;
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
private:
	FVector Base;
	float T = 0.f;
	virtual void BeginPlay() override;
};

/** The laptop in the broom closet: opens the laptop screen. */
UCLASS()
class NIGHTSHIFT_API ANSLaptop : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSLaptop();
	virtual void BeginPlay() override { Super::BeginPlay(); OnConstruction(GetActorTransform()); }
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Mesh;
	virtual void OnConstruction(const FTransform& T) override;
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
};

/** A door that swings open as the janitor walks up (the broom closet door). Some are locked to him: NeedItem (Gus's
 *  key ring opens the custodial closets) or bStaffOnly (a badge reader: never for the janitor, though people walking
 *  through still open it, and a quick janitor can slip through behind them). Looking at a locked one says why. */
UCLASS()
class NIGHTSHIFT_API ANSDoor : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSDoor();
	UPROPERTY(EditAnywhere) FName NeedItem;
	UPROPERTY(EditAnywhere) bool bStaffOnly = false;
	UPROPERTY(EditAnywhere) FString LockedText;
	/** It won't open for the janitor right now (and why). */
	bool LockedFor(const class ANSCharacter* By, FString* Why = nullptr) const;
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual bool CanInteract(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
	UPROPERTY(EditAnywhere) float Width = 110.f;
	UPROPERTY(EditAnywhere) float Height = 220.f;
	UPROPERTY(EditAnywhere) FLinearColor Color = FLinearColor(0.95f, 0.55f, 0.25f);
	UPROPERTY(EditAnywhere) FString Sign = TEXT("CUSTODIAN");
	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Hinge;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Panel;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Knob;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class UTextRenderComponent> Label;
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override { Super::BeginPlay(); OnConstruction(GetActorTransform()); }
	virtual void Tick(float Dt) override;
	/** Locked (a lockdown): it won't open for the janitor. People still have keys. */
	bool bLocked = false;
private:
	float Open = 0.f;
};

/** A wall vent up out of reach. The Mop-Driver unscrews it (hold LMB); the cover drops and whatever was hidden
 *  inside tumbles out as pickups. */
UCLASS()
class NIGHTSHIFT_API ANSVent : public AActor
{
	GENERATED_BODY()
public:
	ANSVent();
	virtual void OnConstruction(const FTransform& T) override;
	virtual void BeginPlay() override { Super::BeginPlay(); OnConstruction(GetActorTransform()); }
	virtual void Tick(float Dt) override;
	UPROPERTY(EditAnywhere) TArray<FName> Contents = { TEXT("Flashlight"), TEXT("Memo") };
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Hole;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Cover;
	void Unscrew(float Dt);
	bool IsOpen() const { return Progress >= 1.f; }
	void OpenQuietly();
	float Progress = 0.f;
private:
	float SfxT = 0.f, FallT = -1.f;
	FVector CoverVel;
	void Open();
};

/** The Tape Light stuck to a surface: a spotlight pointing out of it. People who can see it wander over to look. */
UCLASS()
class NIGHTSHIFT_API ANSTapeLight : public AActor, public INSInteractable
{
	GENERATED_BODY()
public:
	ANSTapeLight();
	virtual void BeginPlay() override;
	virtual void Tick(float Dt) override;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Mesh;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class USpotLightComponent> Spot;
	virtual FText GetPrompt(ANSCharacter* By) const override;
	virtual void Interact(ANSCharacter* By) override;
private:
	float CheckT = 0.f;
	TMap<TWeakObjectPtr<AActor>, float> Seen;
};

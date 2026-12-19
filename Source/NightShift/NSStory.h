#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "NSStory.generated.h"

class UTextureRenderTarget2D;

UENUM()
enum class ENSTool : uint8 { None, Mop, Polaroid, MopDriver, TapeLight };

UENUM()
enum class ENSStage : uint8
{
	CheckLaptop,     // start in the broom closet
	RockPaper,       // settle who mops with Gus
	GrabMop,
	CleanMess,       // 3 piles by the grinder
	BackToCloset,
	CraftCamera,     // the anonymous email: fix the Polaroid
	EquipCamera,
	PhotoBoss,
	PostIt,
	Done
};

USTRUCT()
struct FNSEmail
{
	GENERATED_BODY()
	FString From, Subject, Body;
	bool bRead = false;
};

USTRUCT()
struct FNSPhoto
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UTextureRenderTarget2D> Image;
	bool bAlien = false;      // the boss is in it (and the lens shows what he really is)
	bool bPosted = false;
};

USTRUCT()
struct FNSPost
{
	GENERATED_BODY()
	int32 Photo = -1;
	FString Caption;
	float Age = 0.f;
	int32 Likes = 0;
};

/** The demo's story state: objective stage, inventory, gear, photos, the underground feed. */
UCLASS()
class NIGHTSHIFT_API UNSStory : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UNSStory* Get(const UObject* WorldContext);

	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UNSStory, STATGROUP_Tickables); }
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }
	virtual void OnWorldBeginPlay(UWorld& World) override;

	// --- objective
	ENSStage Stage = ENSStage::CheckLaptop;
	void SetStage(ENSStage S);
	FText ObjectiveText() const;
	int32 MessTotal = 3, MessCleaned = 0;
	void OnMessCleaned();

	// --- toasts (short lines at the bottom of the screen)
	struct FToast { FString Text; float Time; FLinearColor Color; };
	TArray<FToast> Toasts;
	void Toast(const FString& Text, FLinearColor Color = FLinearColor::White, float Seconds = 4.f);

	// --- inventory and gear
	TMap<FName, int32> Items;         // DuctTape, BustedPolaroid, FlashCube, ...
	TSet<ENSTool> OwnedTools;
	ENSTool Equipped = ENSTool::None;
	void AddItem(FName Id, int32 N = 1);
	static FText ItemName(FName Id);
	bool Equip(ENSTool T);
	bool HasMop() const { return OwnedTools.Contains(ENSTool::Mop) || OwnedTools.Contains(ENSTool::MopDriver); }
	bool MopInHand() const { return Equipped == ENSTool::Mop || Equipped == ENSTool::MopDriver; }
	static FText ToolName(ENSTool T);

	/** In = items used up; NeedTool = a tool you must own (it's upgraded into the result if Replaces). */
	struct FRecipe { FName Out; ENSTool Tool; TArray<FName> In; FString Blurb; ENSTool NeedTool = ENSTool::None; bool bReplaces = false; };
	TArray<FRecipe> Recipes;
	bool CanCraft(int32 I) const;
	bool Craft(int32 I);

	// --- mail, photos, posts
	TArray<FNSEmail> Inbox;
	void Mail(const FString& From, const FString& Subject, const FString& Body);
	int32 Unread() const;

	UPROPERTY() TArray<FNSPhoto> Photos;
	TArray<FNSPost> Posts;
	int32 Followers = 0;
	float FollowerAccum = 0.f;
	void Post(int32 Photo, const FString& Caption);
	static TArray<FString> Captions(bool bAlien);

	// --- photo flash (HUD reads it)
	float FlashT = 0.f;
	int32 ShowPhoto = -1;
	float ShowPhotoT = 0.f;

	bool bGusGone = false;

	// --- end card
	float DoneT = 0.f;
};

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
	Promoted,        // Dec 30: a little later Ms. Hatch (Facilities) comes over: promoted, Gus's keys (ANSPromotion)
	ArenaJob,        // work order: clean up Arena 1 on Sub-level B (ANSArena)
	BackToCloset,    // the Underground called: come to the drain in your closet
	FindCamera,      // sneak into Signal & Imaging (Level 2): the camera they threw out
	CraftCamera,     // the note on the busted Polaroid: fix it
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

/** A work order ("go clean up this mess", Dec 30): Data/jobs/orders.json. The messes for it are ANSPoop actors with
 *  Job = Id; cleaning them all completes it. */
USTRUCT()
struct FNSOrder
{
	GENERATED_BODY()
	FString Id, Title, Objective, Floor;
	FString From, Subject, Body;                    // the mail it comes in
	FString DoneToast, DoneFrom, DoneSubject, DoneBody;
	FString Next;                                   // the order after this one
	float NextDelay = 10.f;
	bool bGiven = false, bDone = false;
	int32 Cleaned = 0, Total = 0;
};

USTRUCT()
struct FNSPhoto
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UTextureRenderTarget2D> Image;
	bool bAlien = false;      // the boss is in it (and the lens shows what he really is)
	bool bPosted = false;
	FString Caption;          // set when it's evidence for the quest board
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
	/** The stage's own line (no work orders, no chase or job overriding it). */
	FString StageObjective() const;
	FText ObjectiveTextOld() const;
	int32 MessTotal = 3, MessCleaned = 0;
	/** A mess was mopped: Job = its work order (empty: one of the opening's three). */
	void OnMessCleaned(const FString& Job = FString());

	// --- work orders (Data/jobs/orders.json)
	UPROPERTY() TArray<FNSOrder> Orders;
	int32 FindOrder(const FString& Id) const;
	/** Hand it out: the mail, the objective, the count of its messes. */
	void GiveOrder(const FString& Id);
	bool OrderDone(const FString& Id) const { const int32 I = FindOrder(Id); return Orders.IsValidIndex(I) && Orders[I].bDone; }
	bool OrderGiven(const FString& Id) const { const int32 I = FindOrder(Id); return Orders.IsValidIndex(I) && Orders[I].bGiven; }
	/** The given, unfinished orders the stage's objective doesn't already cover: "Work order: ...  (1/3)". */
	FString OrderLines() const;
	/** Count each order's messes in this level (the ones still dirty plus the ones done). */
	void CountOrders();
	/** All its messes are clean: the toast, the thank-you mail, the next order. */
	void CompleteOrder(int32 I);
	void LoadOrders();
	FString NextOrder;
	float NextOrderT = -1.f;

	// --- things the story remembers happened ("trial": Arena 1's trial is over)
	TSet<FString> Flags;

	// --- reading something (ANSClue): the paper on screen
	FString ReadTitle, ReadBody;
	TWeakObjectPtr<AActor> ReadFrom;
	void Read(AActor* From, const FString& Title, const FString& Body);
	void StopReading();
	bool IsReading() const { return !ReadBody.IsEmpty(); }

	// --- the keychain flashlight on Gus's key ring (F)
	bool bTorchOn = false;
	bool HasKeyRing() const { const int32* N = Items.Find(TEXT("KeyRing")); return N && *N > 0; }

	// --- a scene's own chip and objective (the arena's countdown)
	FString SceneText, SceneObjective;
	FLinearColor SceneColor = FLinearColor::White;

	// --- toasts (short lines at the bottom of the screen)
	struct FToast { FString Text; float Time; FLinearColor Color; };
	TArray<FToast> Toasts;
	bool bPauseToasts = false;      // the HUD's hidden (talking at a grate): toasts wait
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
	/** The level's music (Dec 24, music-lab: Art/music, imported as M_*): Graveyard Shift in the plant, Lights Out on
	 *  the jobs, swelling as the guards grow suspicious. */
	UPROPERTY() TObjectPtr<class UAudioComponent> Music;
	float MusicVol = 0.f;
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
	bool bTravelled = false;
	bool bEndSeen = false;            // back after night one: its end card is done with

	// --- stealth jobs (ANSMission writes these every frame for the HUD)
	FString MissionObjective;         // replaces the objective card's text when set
	float Detect = 0.f;               // the most suspicious guard, 0..1
	bool bTrespass = false;           // in a restricted area where they can see you
	bool bHiddenNow = false;          // in a locker or a duct
	bool bCaughtNow = false;
	float Blackout = 0.f;             // caught: the screen fades out and back in
	float TravelBlack = 0.f;          // going through the tunnels: the same, with words
	FString EndTitle, EndLine;        // a job's end card
	FString BlackoutText = TEXT("CAUGHT");   // what the fade says
	// --- tailing someone (ANSTailJob writes these every frame for the HUD)
	FString TailText;                 // "TAILING  14 m", "TOO CLOSE", "LOSING HIM" (empty: no tail)
	FLinearColor TailColor = FLinearColor::White;
	FString WatchText;                // "HE'S LOOKING BACK" while he checks behind him (empty: he isn't)
	TArray<FString> CaseFile;         // the evidence the job wants: "[x] the handoff" lines
	float ZoomAmt = 0.f;              // looking through the lens (ANSCharacter)
	// --- a chase (ANSChase writes these every frame while one runs)
	FString ChaseText;                // "RUN!", "HIDE!  6", "SEARCHING FOR YOU..." (empty: no chase)
	FLinearColor ChaseColor = FLinearColor::White;
	FString ChaseObjective;           // replaces the objective while it runs
	float ChaseHeat = 0.f;            // 0..1 how close they are (the eye meter, the music)
	// --- the map (M): big or small
	bool bBigMap = false;
	float EndT = -1.f;
};

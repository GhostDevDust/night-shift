#pragma once
#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "NSStory.h"
#include "NSCarry.generated.h"

class UNSQuests;

/** A sewer grate you've been to: a stop on the Underground's tunnels. */
USTRUCT()
struct FNSStop
{
	GENERATED_BODY()
	FString Id, Name, Map;
};

/** What carries over when you move between buildings (the sewer tunnels, or night one handing over to the bank):
 *  the story (tools, items, mail, photos, posts), what you know (quest cards, conversations, the Underground), how
 *  far each job got, what's already taken or cleaned in each level, and the grates you've been to. It lives on the
 *  GameInstance, so it survives OpenLevel. Nothing is written to disk: quitting the game still starts over. */
UCLASS()
class NIGHTSHIFT_API UNSCarry : public UGameInstanceSubsystem
{
	GENERATED_BODY()
public:
	static UNSCarry* Get(const UObject* Ctx);
	static FString MapOf(const UWorld* W);

	// --- the tunnels
	TArray<FNSStop> Stops;
	void Visit(const FString& Id, const FString& Name, const FString& Map);
	const FNSStop* FindStop(const FString& Id) const;
	/** Leave this level for another: save everything, then load it (arriving next to grate ArriveId, if any). */
	void Go(UWorld* From, const FString& Map, const FString& ArriveId = FString());
	FString ArriveAt;          // put the player by this grate when the next level starts
	bool bArriving = false;    // ...and fade in from black
	/** The pause menu's Travel (Dec 31): keep everything (like the tunnels: quests, items, what's done) and load Map;
	 *  once it's up the player controller runs WarpCmds (console commands; "+secs cmd" waits) behind a fade.
	 *  bFresh: forget it all instead (a new game from there). */
	void Warp(UWorld* From, const FString& Map, const FString& Name, const TArray<FString>& Cmds, bool bFresh = false);
	void Forget();
	TArray<FString> WarpCmds;
	FString WarpName;
	bool bWarping = false;

	// --- carrying over
	bool HasSave() const { return bHave; }
	void Save(UWorld* W);
	void RestoreStory(UNSStory* S) const;
	void RestoreQuests(UNSQuests* Q) const;
	/** Once a level's actors exist: what's gone stays gone (taken pickups, cleaned messes, opened vents, Gus). */
	void RestoreWorld(UWorld* W) const;
	void MarkGone(const AActor* A);

	struct FJob { int32 Step = 0; int32 Caught = 0; bool bPhoto = false; float Elapsed = 0.f; };
	/** Heat (Dec 24): how much the aliens have noticed you, 0..5. Being caught (or made) and posting what the lens
	 *  sees raise it; a job done clean lowers it. Guards notice you a little quicker for each point. */
	int32 Heat = 0;
	static int32 HeatOf(const UObject* Ctx) { const UNSCarry* C = Get(Ctx); return C ? C->Heat : 0; }
	static void AddHeat(const UObject* Ctx, int32 D, class UNSStory* Say = nullptr);
	TMap<FString, FJob> Jobs;  // stealth jobs by title

private:
	bool bHave = false;
	// the story
	ENSStage Stage = ENSStage::CheckLaptop;
	int32 MessCleaned = 0;
	TMap<FName, int32> Items;
	TSet<ENSTool> Tools;
	ENSTool Equipped = ENSTool::None;
	TArray<FNSEmail> Inbox;
	UPROPERTY() TArray<FNSPhoto> Photos;    // holds the photos' render targets across levels
	TArray<FNSPost> Posts;
	int32 Followers = 0;
	float FollowerAccum = 0.f;
	bool bGusGone = false, bTravelled = false, bTorchOn = false;
	UPROPERTY() TArray<FNSOrder> Orders;     // work orders: given, done, how many mopped
	TSet<FString> Flags;
	// what you know
	struct FCard { uint8 State = 0; int32 Photo = -1; double KnownAt = 0.0; bool bPassed = false; };
	struct FQuest { bool bStarted = false, bOnBoard = false, bSolved = false; double StartedAt = 0.0; };
	struct FContact { bool bSpotted = false, bMet = false, bCalled = false; };
	TMap<FString, FCard> Cards;
	TMap<FString, FQuest> Quests;
	TMap<FString, bool> ConvosDone;
	TMap<FString, FContact> Contacts;
	double Seq = 0.0;
	// per level: names of placed things that are gone
	TMap<FString, TSet<FString>> Gone;
};

#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "NSQuests.generated.h"

class ANSSupervisor;

/** Hidden: you don't know it yet. Known: in your head (or your pocket) - pin it on the board. Pinned: on the board. */
enum class ENSCardState : uint8 { Hidden, Known, Pinned };

/** One thing on the quest board: a handwritten note or a photo. Loaded from Data/quests/*.json (docs/QUESTS.md). */
struct FNSCard
{
	FString Id, Quest;
	bool bPhoto = false;
	FString Text;                 // the handwriting on the note (photos: the caption scribbled on the print)
	FString Detail;               // what you know about it, shown when you look at it on the board
	FString Found;                // said when you learn it (photos: when you snap it)
	FString Paper = TEXT("yellow");   // yellow | white | pink | blue
	FString Ink = TEXT("blue");       // blue | red | pencil | black
	// how you learn it (one of these)
	FString Heard;                // a conversation id: overhearing it
	FString PhotoOf;              // an actor tag (e.g. cow:221): getting that actor in a Polaroid
	float PhotoRange = 800.f;
	FString After;                // a card id: pinning that one makes you think of this
	FString Seen;                 // a contact id: first time you spot their eyes in a grate
	FString Talked;               // a contact id: first time you talk to them
	FString PassedOf;             // a card id: passing that card down to a contact
	FString Read;                 // a clue id (ANSClue): reading it
	// where it goes
	FVector2D At = FVector2D::ZeroVector;   // cm from the board's centre, x to the right, y up
	bool bHasAt = false;
	float Tilt = 0.f;
	TArray<FString> Links;        // red string to these cards
	// state
	ENSCardState State = ENSCardState::Hidden;
	int32 Photo = -1;             // UNSStory::Photos index
	double KnownAt = 0.0;
	bool bPassed = false;         // handed down a grate to the Underground
};

struct FNSQuestLine
{
	FString Id, Title, Solved;
	struct FStep { FString Until, Text; };
	TArray<FStep> Steps;          // the current objective: the first step whose card you don't know yet
	bool bStarted = false;        // you know something about it
	bool bOnBoard = false;        // something about it is pinned up
	bool bSolved = false;         // every card is pinned
	double StartedAt = 0.0;
};

/** People talking on the floor. Get close enough (not too close) and you overhear it. */
struct FNSConvo
{
	FString Id, Quest;
	TArray<FString> Speakers;     // ANSSupervisor Body or DisplayName
	TArray<FString> Names;        // how the subtitles name them
	struct FLine { int32 Who = 0; FString Say; };
	TArray<FLine> Lines;
	TArray<FString> Requires;     // "opening" (Gus is gone), "mop", "known:<card>", "pinned:<card>", "item:<Id>", "order:<id>" (done), "stage:<Name>" (reached), "flag:<name>"
	float Hear = 650.f;           // starts when you're this close to them
	float Spread = 520.f;         // ...and they're standing this close together
	FString TooClose = TEXT("Do you MIND, custodian?");
	/** Said to you (the promotion): no clamming up when you're close, and they look at you. */
	bool bDirect = false;
	/** Never starts by itself: something in the story starts it (StartConvo). */
	bool bManual = false;
	// runtime
	enum class EState : uint8 { Waiting, Playing, Done };
	EState State = EState::Waiting;
	int32 Line = -1;
	float LineT = 0.f, Cool = 0.f, MetT = 0.f, CheckT = 0.f;
	TArray<TWeakObjectPtr<ANSSupervisor>> Who;
};

/** People you pass what you know to: the Underground, eyes behind the sewer grates (ANSGrate). What they say when
 *  you first spot them, when you first talk, when you come back, and when you hand them each card. */
struct FNSContact
{
	struct FLine { int32 Who = 0; FString Say; };
	struct FTake { FString Card; TArray<FLine> Lines; };
	FString Id, Quest;
	TArray<FString> Names;        // who's talking (index = FLine::Who); the first one does the shrugging
	TArray<FString> Requires;     // same as conversations: "opening", "mop", "known:<card>", "pinned:<card>"
	TArray<FLine> Call;           // whispered up the drains once, wherever you are, when Requires is first met
	FString StoryCalled, StoryMet;   // ENSStage names: the story moves on (never back) when they call / after the first talk
	TArray<FLine> Spotted, Intro, Company;   // first sighting / first talk / one of them walks up mid-talk
	TArray<FString> Psst, Hello, Shrug, Empty;  // coming near later / opening a talk / a card they can't use / nothing pinned
	TArray<FTake> Takes;
	// state
	bool bSpotted = false, bMet = false, bCalled = false;
	float CallWait = 0.f;         // how long Requires has been met (the call waits a moment)
};

/** The quest board's brain: questlines, their cards (notes and photos), and the conversations you can overhear.
 *  The board (ANSQuestBoard) shows it; the HUD shows what it wants next. */
UCLASS()
class NIGHTSHIFT_API UNSQuests : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UNSQuests* Get(const UObject* WorldContext);
	virtual void OnWorldBeginPlay(UWorld& World) override;
	virtual void Tick(float Dt) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UNSQuests, STATGROUP_Tickables); }
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

	TArray<FNSCard> Cards;
	TArray<FNSQuestLine> Quests;
	double Seq = 0.0;             // order things were learned in (carries across levels)
	TArray<FNSConvo> Convos;
	TArray<FNSContact> Contacts;

	int32 FindCard(const FString& Id) const;
	int32 FindContact(const FString& Id) const;
	int32 FindQuest(const FString& Id) const;
	int32 FindConvo(const FString& Id) const;

	/** Learned it out in the plant: it's on your mind (or in your pocket) until you pin it on the board. */
	void Learn(int32 Card, int32 Photo = -1, bool bQuiet = false);
	/** Known but not on the board yet, oldest first. */
	TArray<int32> Pending() const;
	int32 NumPending() const { return Pending().Num(); }
	int32 NumPinned() const;
	/** On the board now (the board calls this as the pin goes in). Cards it makes you think of become Known. */
	void Pin(int32 Card);
	/** Read something (ANSClue): cards with learn.read = ClueId come to mind. */
	void OnRead(const FString& ClueId);
	/** The Polaroid just took photo N from Eye looking along Fwd: is anything a quest wants in it? */
	void OnPhoto(int32 Photo, const FVector& Eye, const FVector& Fwd, float HalfAngle = 31.f, float RangeScale = 1.f);

	/** HUD: what the quest board wants you to do next (empty: nothing). */
	FString HudObjective() const;
	/** The current objective of one questline (empty when every step is known). */
	FString StepText(int32 Quest) const;

	/** Board announcements ("NEW QUEST: Cow 221"). */
	FString Banner;
	float BannerT = 0.f;

	// --- the Underground (and any other contacts)
	bool ContactReady(int32 C) const;
	/** You spotted them: true the first time (cards with learn.seen become mental notes). */
	bool OnSeen(int32 C);
	/** Your first real talk is over (cards with learn.talked). */
	void OnTalked(int32 C);
	/** Hand a pinned card down the grate: what they say back. Cards with learn.passed = that card come to mind. */
	TArray<FNSContact::FLine> PassAlong(int32 C, int32 Card, bool& bUseful);
	FString SpeakerName(int32 C, int32 Who) const;
	/** Move the story on to this stage (an ENSStage name), never back. */
	void AdvanceStory(const FString& StageName);
	/** A contact's call is being whispered right now (its lines still going up on the subtitles). */
	bool IsCalling() const { return CallQ.Num() > 0 || CallT > 0.f; }
	/** Subtitles from anything (grates, cutscenes). */
	void Subtitle(const FString& Who, const FString& Line, float Secs);

	// --- conversations
	void StartConvo(int32 C);     // play it now, wherever they are (testing)
	void FinishConvo(int32 C);    // as if you heard every word (testing)
	FString SubWho, SubLine;      // subtitle
	float SubT = 0.f;
	bool bBoardOpen = false;      // conversations don't start while you're at the board

private:
	// a contact's call, line by line
	TArray<FNSContact::FLine> CallQ;
	int32 CallFrom = INDEX_NONE;
	float CallT = 0.f;
	void TickCalls(float Dt);
	void LoadAll();
	void LoadFile(const FString& Path);
	bool Met(FNSConvo& C) const { return MetAll(C.Requires); }
	bool MetAll(const TArray<FString>& Requires) const;
	bool ResolveSpeakers(FNSConvo& C);
	bool Centre(const FNSConvo& C, FVector& Mid, float& Spread) const;
	void TickConvo(FNSConvo& C, float Dt);
	void SayLine(FNSConvo& C);
	void EndConvo(FNSConvo& C, bool bHeard, const FString& Why = FString());
	void UpdateQuests();
};
